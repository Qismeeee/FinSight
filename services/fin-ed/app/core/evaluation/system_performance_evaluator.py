"""
System Performance Evaluation
Implements Section 5.5: SYSTEM PERFORMANCE EVALUATION

Metrics:
- Latency: p50, p95, p99
- Throughput: requests/second
- Resource Utilization
"""

import asyncio
import logging
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import numpy as np

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("psutil not available. Resource utilization metrics will be limited.")

from app.core.evaluation.framework import (
    EvaluationFramework, EvaluationConfig, EvaluationComponent,
    SystemPerformanceMetrics
)

if not PSUTIL_AVAILABLE:
    logger = logging.getLogger(__name__)
else:
    logger = logging.getLogger(__name__)


class SystemPerformanceEvaluator:
    """System performance evaluator"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.framework = EvaluationFramework(config)
        self.latency_measurements: List[float] = []
        self.resource_measurements: List[Dict[str, float]] = []
    
    async def measure_endpoint_latency(
        self,
        endpoint: str,
        request_fn,  # Async function that makes the request
        num_requests: int = 100,
        concurrency: int = 10
    ) -> SystemPerformanceMetrics:
        """
        Measure endpoint latency under load.
        
        Args:
            endpoint: Endpoint name/URL
            request_fn: Async function to make request
            num_requests: Number of requests to make
            concurrency: Number of concurrent requests
        
        Returns:
            SystemPerformanceMetrics
        """
        logger.info(f"Measuring latency for {endpoint}: {num_requests} requests, {concurrency} concurrent")
        
        async def make_request():
            start = time.time()
            try:
                await request_fn()
                return (time.time() - start) * 1000  # Convert to ms
            except Exception as e:
                logger.error(f"Request failed: {e}")
                return None
        
        # Create semaphore for concurrency control
        semaphore = asyncio.Semaphore(concurrency)
        
        async def bounded_request():
            async with semaphore:
                return await make_request()
        
        # Run requests
        start_time = time.time()
        tasks = [bounded_request() for _ in range(num_requests)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        total_time = time.time() - start_time
        
        # Filter out None and exceptions
        latencies = [r for r in results if r is not None and not isinstance(r, Exception)]
        errors = len([r for r in results if r is None or isinstance(r, Exception)])
        
        if not latencies:
            logger.warning("No successful requests")
            return SystemPerformanceMetrics(
                p50_latency_ms=0.0,
                p95_latency_ms=0.0,
                p99_latency_ms=0.0,
                avg_latency_ms=0.0,
                max_latency_ms=0.0,
                min_latency_ms=0.0,
                throughput_rps=0.0,
                error_rate=1.0,
                endpoint=endpoint,
                requests_processed=0
            )
        
        # Compute percentiles
        p50 = np.percentile(latencies, 50)
        p95 = np.percentile(latencies, 95)
        p99 = np.percentile(latencies, 99)
        
        return SystemPerformanceMetrics(
            p50_latency_ms=float(p50),
            p95_latency_ms=float(p95),
            p99_latency_ms=float(p99),
            avg_latency_ms=float(np.mean(latencies)),
            max_latency_ms=float(np.max(latencies)),
            min_latency_ms=float(np.min(latencies)),
            throughput_rps=len(latencies) / total_time,
            error_rate=errors / num_requests,
            endpoint=endpoint,
            requests_processed=len(latencies)
        )
    
    async def measure_resource_utilization(
        self,
        duration_seconds: int = 60,
        interval_seconds: float = 1.0
    ) -> Dict[str, Any]:
        """
        Measure system resource utilization.
        
        Returns:
            {
                'cpu': {'avg': float, 'max': float, 'p95': float},
                'memory': {'avg_mb': float, 'max_mb': float, 'p95_mb': float},
                'disk_io': {...},
                'network_io': {...}
            }
        """
        if not PSUTIL_AVAILABLE:
            logger.warning("psutil not available. Skipping resource utilization measurement.")
            return {
                'cpu': {'avg': 0.0, 'max': 0.0, 'p95': 0.0},
                'memory': {'avg_mb': 0.0, 'max_mb': 0.0, 'p95_mb': 0.0},
                'duration_seconds': duration_seconds,
                'num_samples': 0,
                'note': 'psutil not available'
            }
        
        logger.info(f"Measuring resource utilization for {duration_seconds}s")
        
        measurements = []
        process = psutil.Process()
        
        start_time = time.time()
        while time.time() - start_time < duration_seconds:
            cpu_percent = process.cpu_percent(interval=0.1)
            memory_info = process.memory_info()
            memory_mb = memory_info.rss / 1024 / 1024
            
            measurements.append({
                'cpu_percent': cpu_percent,
                'memory_mb': memory_mb,
                'timestamp': time.time()
            })
            
            await asyncio.sleep(interval_seconds)
        
        if not measurements:
            return {}
        
        cpu_values = [m['cpu_percent'] for m in measurements]
        memory_values = [m['memory_mb'] for m in measurements]
        
        return {
            'cpu': {
                'avg': float(np.mean(cpu_values)),
                'max': float(np.max(cpu_values)),
                'p95': float(np.percentile(cpu_values, 95))
            },
            'memory': {
                'avg_mb': float(np.mean(memory_values)),
                'max_mb': float(np.max(memory_values)),
                'p95_mb': float(np.percentile(memory_values, 95))
            },
            'duration_seconds': duration_seconds,
            'num_samples': len(measurements)
        }
    
    async def run_evaluation(
        self,
        endpoints: List[Dict[str, Any]]  # List of {endpoint, request_fn, num_requests, concurrency}
    ) -> Dict[str, Any]:
        """Run complete system performance evaluation"""
        logger.info(f"Starting system performance evaluation: {len(endpoints)} endpoints")
        
        endpoint_metrics = {}
        
        for endpoint_config in endpoints:
            endpoint = endpoint_config['endpoint']
            metrics = await self.measure_endpoint_latency(
                endpoint=endpoint,
                request_fn=endpoint_config['request_fn'],
                num_requests=endpoint_config.get('num_requests', 100),
                concurrency=endpoint_config.get('concurrency', 10)
            )
            endpoint_metrics[endpoint] = metrics
        
        # Measure resource utilization
        resource_metrics = await self.measure_resource_utilization(
            duration_seconds=60
        )
        
        summary = {
            'endpoint_metrics': {
                endpoint: {
                    'p50_latency_ms': m.p50_latency_ms,
                    'p95_latency_ms': m.p95_latency_ms,
                    'p99_latency_ms': m.p99_latency_ms,
                    'avg_latency_ms': m.avg_latency_ms,
                    'throughput_rps': m.throughput_rps,
                    'error_rate': m.error_rate,
                    'requests_processed': m.requests_processed
                }
                for endpoint, m in endpoint_metrics.items()
            },
            'resource_utilization': resource_metrics
        }
        
        # Save raw outputs
        self.framework.save_raw_outputs([
            asdict(m) for m in endpoint_metrics.values()
        ])
        
        self.framework.results = summary
        return summary

