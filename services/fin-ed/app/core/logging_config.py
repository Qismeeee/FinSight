"""
Structured logging configuration for FinSight RAG pipeline.
Provides JSON logging with request tracking and context enrichment.
"""

import logging
import logging.config
import sys
from typing import Any, Dict, Optional
from datetime import datetime
import json
import traceback
from contextvars import ContextVar

from app.core.config import get_settings

# Context variable for request tracking
request_id_ctx: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
user_id_ctx: ContextVar[Optional[str]] = ContextVar("user_id", default=None)


class JSONFormatter(logging.Formatter):
    """
    Custom JSON formatter for structured logging.
    Outputs log records as JSON objects for easy parsing and analysis.
    """
    
    def __init__(
        self,
        include_extra: bool = True,
        include_context: bool = True,
        **kwargs
    ):
        super().__init__(**kwargs)
        self.include_extra = include_extra
        self.include_context = include_context
    
    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record as JSON string.
        
        Args:
            record: LogRecord to format
            
        Returns:
            str: JSON-formatted log message
        """
        # Base log data
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add request context if available
        if self.include_context:
            request_id = request_id_ctx.get()
            user_id = user_id_ctx.get()
            
            if request_id:
                log_data["request_id"] = request_id
            if user_id:
                log_data["user_id"] = user_id
        
        # Add exception information if present
        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                "traceback": traceback.format_exception(*record.exc_info),
            }
        
        # Add extra fields from record
        if self.include_extra:
            # Standard fields to exclude
            exclude_fields = {
                "name", "msg", "args", "created", "filename", "funcName",
                "levelname", "levelno", "lineno", "module", "msecs",
                "message", "pathname", "process", "processName",
                "relativeCreated", "thread", "threadName", "exc_info",
                "exc_text", "stack_info", "taskName"
            }
            
            extra = {
                key: value
                for key, value in record.__dict__.items()
                if key not in exclude_fields
            }
            
            if extra:
                log_data["extra"] = extra
        
        return json.dumps(log_data, default=str)


class ColoredFormatter(logging.Formatter):
    """
    Colored console formatter for development environments.
    Adds ANSI color codes for better readability in terminal.
    """
    
    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",      # Cyan
        "INFO": "\033[32m",       # Green
        "WARNING": "\033[33m",    # Yellow
        "ERROR": "\033[31m",      # Red
        "CRITICAL": "\033[35m",   # Magenta
        "RESET": "\033[0m",       # Reset
    }
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors."""
        color = self.COLORS.get(record.levelname, self.COLORS["RESET"])
        reset = self.COLORS["RESET"]
        
        # Format timestamp
        timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        
        # Build colored log message
        log_parts = [
            f"{color}{record.levelname:<8}{reset}",
            f"[{timestamp}]",
            f"{record.name}",
            f"- {record.getMessage()}"
        ]
        
        # Add request ID if available
        request_id = request_id_ctx.get()
        if request_id:
            log_parts.insert(3, f"[{request_id[:8]}]")
        
        message = " ".join(log_parts)
        
        # Add exception info if present
        if record.exc_info:
            message += f"\n{self.formatException(record.exc_info)}"
        
        return message


def get_log_level(level_name: str) -> int:
    """
    Convert log level name to logging level constant.
    
    Args:
        level_name: Log level name (DEBUG, INFO, etc.)
        
    Returns:
        int: logging module constant
    """
    return getattr(logging, level_name.upper(), logging.INFO)


def configure_logging() -> None:
    """
    Configure application-wide logging based on settings.
    Sets up formatters, handlers, and loggers.
    """
    settings = get_settings()
    
    # Determine log level
    log_level = get_log_level(settings.LOG_LEVEL)
    
    # Choose formatter based on environment and format setting
    if settings.LOG_FORMAT.lower() == "json" or settings.is_production():
        formatter = JSONFormatter()
    else:
        formatter = ColoredFormatter()
    
    # Configure console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    
    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    
    # Configure third-party loggers
    _configure_third_party_loggers(settings)
    
    # Log configuration info
    logging.info(
        "Logging configured",
        extra={
            "log_level": settings.LOG_LEVEL,
            "log_format": settings.LOG_FORMAT,
            "environment": settings.ENVIRONMENT,
        }
    )


def _configure_third_party_loggers(settings) -> None:
    """
    Configure log levels for third-party libraries.
    Reduces noise from verbose libraries in production.
    
    Args:
        settings: Application settings
    """
    # Set levels for noisy third-party loggers
    third_party_levels = {
        "uvicorn": logging.INFO,
        "uvicorn.access": logging.WARNING if settings.is_production() else logging.INFO,
        "uvicorn.error": logging.ERROR,
        "fastapi": logging.INFO,
        "sqlalchemy.engine": logging.WARNING if settings.is_production() else logging.INFO,
        "sqlalchemy.pool": logging.WARNING,
        "sqlalchemy.orm": logging.WARNING,
        "asyncpg": logging.WARNING,
        "httpx": logging.WARNING,
        "httpcore": logging.WARNING,
        "openai": logging.WARNING,
    }
    
    for logger_name, level in third_party_levels.items():
        logging.getLogger(logger_name).setLevel(level)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the given name.
    
    Args:
        name: Logger name (usually __name__)
        
    Returns:
        logging.Logger: Configured logger instance
    """
    return logging.getLogger(name)


def set_request_id(request_id: str) -> None:
    """
    Set request ID in context for request tracking.
    
    Args:
        request_id: Unique request identifier
    """
    request_id_ctx.set(request_id)


def get_request_id() -> Optional[str]:
    """
    Get current request ID from context.
    
    Returns:
        Optional[str]: Request ID if set, None otherwise
    """
    return request_id_ctx.get()


def set_user_id(user_id: str) -> None:
    """
    Set user ID in context for user tracking.
    
    Args:
        user_id: User identifier
    """
    user_id_ctx.set(user_id)


def get_user_id() -> Optional[str]:
    """
    Get current user ID from context.
    
    Returns:
        Optional[str]: User ID if set, None otherwise
    """
    return user_id_ctx.get()


def clear_context() -> None:
    """Clear all context variables."""
    request_id_ctx.set(None)
    user_id_ctx.set(None)


class RequestLogger:
    """
    Context manager for request-scoped logging.
    Automatically sets and clears request context.
    """
    
    def __init__(self, request_id: str, user_id: Optional[str] = None):
        """
        Initialize request logger.
        
        Args:
            request_id: Unique request identifier
            user_id: Optional user identifier
        """
        self.request_id = request_id
        self.user_id = user_id
        self.logger = get_logger("request")
        self.start_time = None
    
    def __enter__(self):
        """Enter context - set request tracking."""
        set_request_id(self.request_id)
        if self.user_id:
            set_user_id(self.user_id)
        
        self.start_time = datetime.utcnow()
        self.logger.info("Request started")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context - log completion and clear tracking."""
        duration = (datetime.utcnow() - self.start_time).total_seconds()
        
        if exc_type is None:
            self.logger.info(
                "Request completed",
                extra={"duration_seconds": duration}
            )
        else:
            self.logger.error(
                "Request failed",
                extra={
                    "duration_seconds": duration,
                    "exception_type": exc_type.__name__,
                    "exception_message": str(exc_val),
                },
                exc_info=(exc_type, exc_val, exc_tb)
            )
        
        clear_context()
        return False  # Don't suppress exceptions


# Initialize logging on module import
configure_logging()
