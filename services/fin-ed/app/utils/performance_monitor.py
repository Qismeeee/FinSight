import time
import functools
import asyncio
from typing import Dict, List, Any
from dataclasses import dataclass, field
from contextlib import asynccontextmanager
import logging

logger = logging.getLogger(__name__)

@dataclass
class PerformanceMetrics:
    """Performance metrics tracker"""
    operation: str
    start_time: float = field(default_factory=time.perf_counter)
    end_time: float = 0.0
    duration: float = 0.0
    success: bool = True
    error: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def finish(self, success: bool = True, error: str = "", **metadata):
        self.end_time = time.perf_counter()
        self.duration = self.end_time - self.start_time
        self.success = success
        self.error = error
        self.metadata.update(metadata)
        
        # Log performance
        status = "✅" if success else "❌"
        logger.info(f"{status} {self.operation}: {self.duration*1000:.1f}ms {metadata}")

class PerformanceMonitor:
    """Global performance monitoring"""
    
    def __init__(self):
        self.metrics: List[PerformanceMetrics] = []
        self.active_operations: Dict[str, PerformanceMetrics] = {}
    
    def start_operation(self, operation: str) -> PerformanceMetrics:
        """Start tracking an operation"""
        metric = PerformanceMetrics(operation)
        self.active_operations[operation] = metric
        return metric
    
    def finish_operation(self, operation: str, success: bool = True, error: str = "", **metadata):
        """Finish tracking an operation"""
        if operation in self.active_operations:
            metric = self.active_operations.pop(operation)
            metric.finish(success, error, **metadata)
            self.metrics.append(metric)
            return metric
        return None
    
    @asynccontextmanager
    async def track_async(self, operation: str, **metadata):
        """Async context manager for tracking operations"""
        metric = self.start_operation(operation)
        try:
            yield metric
            metric.finish(success=True, **metadata)
        except Exception as e:
            metric.finish(success=False, error=str(e), **metadata)
            raise
        finally:
            if operation in self.active_operations:
                self.active_operations.pop(operation)
            self.metrics.append(metric)
    
    def get_stats(self, operation_filter: str = None) -> Dict[str, Any]:
        """Get performance statistics"""
        filtered_metrics = self.metrics
        if operation_filter:
            filtered_metrics = [m for m in self.metrics if operation_filter in m.operation]
        
        if not filtered_metrics:
            return {"count": 0}
        
        durations = [m.duration for m in filtered_metrics]
        success_count = sum(1 for m in filtered_metrics if m.success)
        
        return {
            "count": len(filtered_metrics),
            "success_rate": success_count / len(filtered_metrics),
            "avg_duration_ms": sum(durations) / len(durations) * 1000,
            "min_duration_ms": min(durations) * 1000,
            "max_duration_ms": max(durations) * 1000,
            "total_duration_ms": sum(durations) * 1000
        }
    
    def clear(self):
        """Clear all metrics"""
        self.metrics.clear()
        self.active_operations.clear()

# Global monitor instance
monitor = PerformanceMonitor()

def track_performance(operation: str = None, **metadata):
    """Decorator for tracking function performance"""
    def decorator(func):
        op_name = operation or f"{func.__module__}.{func.__name__}"
        
        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                async with monitor.track_async(op_name, **metadata) as metric:
                    result = await func(*args, **kwargs)
                    # Add result metadata if available
                    if hasattr(result, '__len__'):
                        metric.metadata['result_count'] = len(result)
                    return result
            return async_wrapper
        else:
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs):
                metric = monitor.start_operation(op_name)
                try:
                    result = func(*args, **kwargs)
                    # Add result metadata if available
                    result_meta = {}
                    if hasattr(result, '__len__'):
                        result_meta['result_count'] = len(result)
                    metric.finish(success=True, **result_meta, **metadata)
                    return result
                except Exception as e:
                    metric.finish(success=False, error=str(e), **metadata)
                    raise
                finally:
                    monitor.metrics.append(metric)
            return sync_wrapper
    return decorator

# Performance targets
PERFORMANCE_TARGETS = {
    "embedding": 100,  # ms per text
    "retrieval": 200,  # ms for vector search  
    "reranking": 300,  # ms for cross-encoder
    "generation": 1000,  # ms for LLM response
    "total_pipeline": 2000  # ms end-to-end
}

def check_performance_targets() -> Dict[str, Any]:
    """Check if we're meeting performance targets"""
    results = {}
    for target_name, target_ms in PERFORMANCE_TARGETS.items():
        stats = monitor.get_stats(target_name)
        if stats["count"] > 0:
            avg_ms = stats["avg_duration_ms"]
            results[target_name] = {
                "target_ms": target_ms,
                "actual_ms": avg_ms,
                "meets_target": avg_ms <= target_ms,
                "performance_ratio": avg_ms / target_ms
            }
    return results