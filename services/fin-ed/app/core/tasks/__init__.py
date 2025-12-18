"""
Celery tasks module for FinSight.
Exports all available background tasks.
"""

from .ingestion import (
    ingest_single_pdf,
    ingest_pdfs
)

__all__ = [
    "ingest_single_pdf",
    "ingest_pdfs"
]
