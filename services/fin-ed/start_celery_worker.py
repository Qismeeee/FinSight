"""
Start Celery worker for FinSight document ingestion.

Usage:
    python start_celery_worker.py
    
Or with specific options:
    celery -A app.core.celery_app worker --loglevel=info --concurrency=2 --queue=fin_ed_ingestion
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.core.celery_app import celery_app


if __name__ == "__main__":
    # Start worker
    celery_app.worker_main(
        argv=[
            "worker",
            "--loglevel=info",
            "--concurrency=2",
            "--queue=fin_ed_ingestion",
            "--hostname=fin-ed-worker@%h"
        ]
    )
