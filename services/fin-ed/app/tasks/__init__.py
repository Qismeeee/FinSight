"""
Tasks package for Financial Education Service
Contains Celery tasks for RAG, evaluation, and content generation
"""

# Import task modules to register them with Celery
from . import rag_tasks
from . import evaluation_tasks
from . import content_tasks

__all__ = ["rag_tasks", "evaluation_tasks", "content_tasks"]