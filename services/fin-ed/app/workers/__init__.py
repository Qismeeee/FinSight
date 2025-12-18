"""
Background workers for fin-ed service.
"""

from .news_crawler import NewsCrawlerWorker

__all__ = ["NewsCrawlerWorker"]
