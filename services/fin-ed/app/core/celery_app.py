"""
Celery application setup for FinSight background task processing.
Handles asynchronous document ingestion and processing tasks.
"""

import logging
from celery import Celery
from kombu import Queue, Exchange
from app.core.config import settings

logger = logging.getLogger(__name__)


def create_celery_app() -> Celery:
    """
    Create and configure Celery application instance.
    
    Returns:
        Configured Celery application
    """
    # Use Redis as both broker and backend (simpler than RabbitMQ on Windows)
    broker_url = settings.celery_broker_url or settings.REDIS_URL
    backend_url = settings.celery_result_backend or settings.REDIS_URL
    
    celery_app = Celery(
        "finsight",
        broker=broker_url,
        backend=backend_url,
        include=["app.core.tasks.ingestion"]
    )
    
    celery_app.conf.update(
        # Task routing
        task_routes={
            "app.core.tasks.ingestion.*": {"queue": "fin_ed_ingestion"}
        },

        # Worker settings
        worker_concurrency=2,
        worker_prefetch_multiplier=1,
        worker_max_tasks_per_child=100,

        # Broker connection settings
        broker_connection_timeout=30,
        broker_connection_retry=True,
        broker_connection_max_retries=10,
        broker_connection_retry_delay=5,
        broker_pool_limit=10,  # Connection pool limit
        broker_heartbeat=30,

        # Connection keepalive settings (for Redis broker)
        broker_transport_options={
            'visibility_timeout': 3600,
            'retry_policy': {
                'timeout': 5.0
            }
        },

        # Serialization
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],

        # Task execution settings
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        task_track_started=True,
        task_time_limit=3600,  # 1 hour hard limit
        task_soft_time_limit=3300,  # 55 minutes soft limit
        
        # Result backend settings
        result_backend=backend_url,
        result_expires=3600,  # Results expire after 1 hour
        result_backend_transport_options={
            "retry_on_timeout": True
        },
        
        # Queue definitions
        task_queues=(
            Queue(
                "fin_ed_ingestion",
                Exchange("fin_ed_ingestion", type="direct"),
                routing_key="fin_ed_ingestion"
            ),
        ),
        
        # Task state tracking
        task_send_sent_event=True,
        worker_send_task_events=True,
        
        # Error handling
        task_annotations={
            "*": {
                "rate_limit": "10/m",
                "max_retries": 3,
                "default_retry_delay": 60
            }
        },
        
        # Timezone settings
        timezone="UTC",
        enable_utc=True,
        
        # Beat scheduler (if needed for periodic tasks)
        beat_schedule={},
    )
    
    logger.info("✅ Celery application configured")
    logger.info(f"Broker: {broker_url}")
    logger.info(f"Backend: {backend_url}")
    
    return celery_app


# Global Celery instance
celery_app = create_celery_app()


@celery_app.task(bind=True)
def debug_task(self):
    """Debug task for testing Celery configuration"""
    logger.info(f"Request: {self.request!r}")
    return {"status": "ok", "worker": self.request.hostname}
