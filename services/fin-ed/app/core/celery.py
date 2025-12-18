"""
Celery configuration for Financial Education Service
Handles async task processing for RAG operations and content generation
"""

import os
from celery import Celery
from kombu import Queue
from .config import settings

# Create Celery app
celery_app = Celery(
    "fin_ed",
    broker=settings.RABBITMQ_URL,  # Use RABBITMQ_URL from docker-compose environment
    backend=settings.REDIS_URL,    # Use REDIS_URL from docker-compose environment
    include=[
        # "app.tasks.rag_tasks",  # Temporarily disabled - requires service implementation
        # "app.tasks.evaluation_tasks",  # Temporarily disabled - requires service implementation
        # "app.tasks.content_tasks"  # Temporarily disabled - requires service implementation
    ]
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Ho_Chi_Minh",
    enable_utc=True,

    # Worker settings
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=1000,

    # Task routing
    task_routes={
        "app.tasks.rag_tasks.*": {"queue": "rag_processing"},
        "app.tasks.evaluation_tasks.*": {"queue": "evaluation"},
        "app.tasks.content_tasks.*": {"queue": "content_generation"},
    },

    # Queue definitions
    task_queues=(
        Queue("rag_processing", routing_key="rag_processing"),
        Queue("evaluation", routing_key="evaluation"),
        Queue("content_generation", routing_key="content_generation"),
        Queue("default", routing_key="default"),
    ),

    # Task priorities
    task_inherit_parent_priority=True,
    task_default_priority=5,

    # Result settings
    result_expires=3600,  # 1 hour
    result_backend_transport_options={
        "master_name": "mymaster"
    },

    # Error handling
    task_reject_on_worker_lost=True,
    task_ignore_result=False,

    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,

    # Security
    broker_transport_options={
        "visibility_timeout": 3600,
        "retry_policy": {
            "timeout": 5.0
        }
    },

    # Beat scheduler (for periodic tasks)
    beat_schedule={
        # Update RAG embeddings every 6 hours
        "update-rag-embeddings": {
            "task": "app.tasks.rag_tasks.update_embeddings",
            "schedule": 21600.0,  # 6 hours in seconds
        },
        # Clean up expired cache every hour
        "cleanup-expired-cache": {
            "task": "app.tasks.content_tasks.cleanup_expired_cache",
            "schedule": 3600.0,  # 1 hour
        },
        # Generate daily reports
        "generate-daily-reports": {
            "task": "app.tasks.evaluation_tasks.generate_daily_analytics",
            "schedule": 86400.0,  # 24 hours
            "options": {"queue": "evaluation"}
        }
    },
)

# Optional: Import tasks to register them
# Note: Tasks are registered via include parameter to avoid circular imports
# from app.tasks import rag_tasks, evaluation_tasks, content_tasks