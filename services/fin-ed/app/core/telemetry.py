"""
OpenTelemetry configuration and utilities for fin-ed service.

Provides distributed tracing with graceful degradation when disabled or unconfigured.
"""

import logging
from contextlib import asynccontextmanager
from functools import wraps
from typing import Any, Callable, Optional, TypeVar

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])

_telemetry_enabled = False
_tracer = None


def setup_telemetry(app, service_name: str = "fin-ed-service") -> None:
    """
    Initialize OpenTelemetry tracing for the FastAPI application.
    
    Args:
        app: FastAPI application instance
        service_name: Name of the service for tracing
    """
    global _telemetry_enabled, _tracer
    
    from app.core.config import settings
    
    if not getattr(settings, "TELEMETRY_ENABLED", False):
        logger.info("Telemetry disabled (TELEMETRY_ENABLED=False)")
        return
    
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.resources import Resource, SERVICE_NAME
        
        resource = Resource(attributes={
            SERVICE_NAME: service_name
        })
        provider = TracerProvider(resource=resource)
        
        otlp_endpoint = getattr(settings, "OTLP_ENDPOINT", None)
        if otlp_endpoint:
            try:
                from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
                exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
                provider.add_span_processor(BatchSpanProcessor(exporter))
                logger.info(f"OTLP exporter configured: {otlp_endpoint}")
            except Exception as e:
                logger.warning(f"Failed to configure OTLP exporter: {e}")
        else:
            logger.info("No OTLP_ENDPOINT configured, spans will not be exported")
        
        trace.set_tracer_provider(provider)
        _tracer = trace.get_tracer(__name__)
        
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            FastAPIInstrumentor.instrument_app(app)
            logger.info("FastAPI instrumentation enabled")
        except Exception as e:
            logger.warning(f"FastAPI instrumentation failed: {e}")
        
        try:
            from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
            HTTPXClientInstrumentor().instrument()
            logger.info("HTTPX instrumentation enabled")
        except Exception as e:
            logger.warning(f"HTTPX instrumentation failed: {e}")
        
        try:
            from opentelemetry.instrumentation.redis import RedisInstrumentor
            RedisInstrumentor().instrument()
            logger.info("Redis instrumentation enabled")
        except Exception as e:
            logger.warning(f"Redis instrumentation failed: {e}")
        
        _telemetry_enabled = True
        logger.info(f"✅ Telemetry initialized for service: {service_name}")
        
    except ImportError as e:
        logger.warning(f"OpenTelemetry packages not installed: {e}")
    except Exception as e:
        logger.error(f"Failed to initialize telemetry: {e}")


def get_tracer():
    """Get the configured tracer or None if telemetry is disabled."""
    global _tracer
    if _tracer is None and _telemetry_enabled:
        try:
            from opentelemetry import trace
            _tracer = trace.get_tracer(__name__)
        except ImportError:
            pass
    return _tracer


def traced(name: Optional[str] = None):
    """
    Decorator for adding OpenTelemetry tracing to async functions.
    
    Gracefully handles disabled telemetry with zero overhead.
    
    Args:
        name: Optional span name (defaults to function name)
        
    Usage:
        @traced("coordinator.handle_message")
        async def handle_message(self, request):
            ...
    """
    def decorator(func: F) -> F:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if not _telemetry_enabled:
                return await func(*args, **kwargs)
            
            tracer = get_tracer()
            if tracer is None:
                return await func(*args, **kwargs)
            
            try:
                from opentelemetry import trace
                from opentelemetry.trace import Status, StatusCode
                
                span_name = name or func.__name__
                with tracer.start_as_current_span(span_name) as span:
                    span.set_attribute("function", func.__name__)
                    span.set_attribute("module", func.__module__)
                    
                    try:
                        result = await func(*args, **kwargs)
                        span.set_status(Status(StatusCode.OK))
                        return result
                    except Exception as e:
                        span.set_status(Status(StatusCode.ERROR, str(e)))
                        span.record_exception(e)
                        raise
            except ImportError:
                return await func(*args, **kwargs)
        
        return wrapper  # type: ignore
    return decorator


def traced_sync(name: Optional[str] = None):
    """
    Decorator for adding OpenTelemetry tracing to sync functions.
    
    Args:
        name: Optional span name (defaults to function name)
    """
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not _telemetry_enabled:
                return func(*args, **kwargs)
            
            tracer = get_tracer()
            if tracer is None:
                return func(*args, **kwargs)
            
            try:
                from opentelemetry import trace
                from opentelemetry.trace import Status, StatusCode
                
                span_name = name or func.__name__
                with tracer.start_as_current_span(span_name) as span:
                    span.set_attribute("function", func.__name__)
                    span.set_attribute("module", func.__module__)
                    
                    try:
                        result = func(*args, **kwargs)
                        span.set_status(Status(StatusCode.OK))
                        return result
                    except Exception as e:
                        span.set_status(Status(StatusCode.ERROR, str(e)))
                        span.record_exception(e)
                        raise
            except ImportError:
                return func(*args, **kwargs)
        
        return wrapper  # type: ignore
    return decorator


@asynccontextmanager
async def trace_span(name: str, attributes: Optional[dict] = None):
    """
    Async context manager for creating custom spans.
    
    Args:
        name: Span name
        attributes: Optional dict of span attributes
        
    Usage:
        async with trace_span("my_operation", {"key": "value"}):
            await do_something()
    """
    if not _telemetry_enabled:
        yield None
        return
    
    tracer = get_tracer()
    if tracer is None:
        yield None
        return
    
    try:
        from opentelemetry.trace import Status, StatusCode
        
        with tracer.start_as_current_span(name) as span:
            if attributes:
                for key, value in attributes.items():
                    span.set_attribute(key, str(value))
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                raise
    except ImportError:
        yield None
