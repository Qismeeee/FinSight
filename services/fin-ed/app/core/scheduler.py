"""
Scheduler for financial data crawling and processing.
Uses APScheduler for cron-like job scheduling.

Jobs:
- Crawl financial news from Vietnamese sources every 6 hours
- Update market data daily
- Clean old data weekly
"""

import logging
from datetime import datetime
from typing import Optional, Dict, Any

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    _APSCHEDULER_AVAILABLE = True
except ImportError:  # pragma: no cover
    # Fail-soft: fin-ed can run without the scheduler dependency in lightweight images.
    AsyncIOScheduler = None  # type: ignore
    CronTrigger = None  # type: ignore
    IntervalTrigger = None  # type: ignore
    _APSCHEDULER_AVAILABLE = False

from app.core.config import settings

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler: Optional["AsyncIOScheduler"] = None


async def crawl_financial_news() -> Dict[str, Any]:
    """
    Crawl financial news from Vietnamese and international sources.
    Called every 6 hours.

    Sources:
    - Vietnamese: VnExpress, CafeF, Tin Nhanh Chứng Khoán, NDH
    - International: Bloomberg, CNBC, MarketWatch, Investing.com, Yahoo Finance
    """
    logger.info("📰 Starting financial news crawl (VN + International)...")
    start_time = datetime.now()

    try:
        from app.workers.news_crawler import NewsCrawlerWorker
        from app.core.news.rss_client import RSSClient

        # Log available sources
        vi_sources = RSSClient.get_vietnamese_sources()
        en_sources = RSSClient.get_international_sources()
        logger.info(
            f"📰 Crawling {len(vi_sources)} VN + {len(en_sources)} EN sources")

        worker = NewsCrawlerWorker(
            fetch_full_content=False,
            generate_summaries=False,
        )

        await worker.initialize()

        # Get max articles from settings
        max_articles = getattr(settings, 'NEWS_CRAWL_MAX_ARTICLES', 100)

        # Crawl all sources (Vietnamese + International)
        stats = await worker.run_crawl(
            sources=None,  # All sources from NEWS_SOURCES
            max_articles=max_articles,
            skip_existing=True,
        )

        await worker.close()

        duration = (datetime.now() - start_time).total_seconds()

        logger.info(
            f"📰 News crawl complete: {stats.articles_ingested} new articles "
            f"({stats.articles_skipped} skipped) in {duration:.1f}s"
        )

        return stats.to_dict()

    except Exception as e:
        logger.error(f"❌ News crawl failed: {e}", exc_info=True)
        return {"error": str(e), "duration": (datetime.now() - start_time).total_seconds()}


async def update_market_data() -> Dict[str, Any]:
    """
    Update stock market data and exchange rates.
    Called daily at 6:00 AM (after market opens).
    """
    logger.info("📈 Starting market data update...")
    start_time = datetime.now()

    try:
        # Placeholder - integrate with VNDirect or other APIs
        # from app.integrations.vndirect_client import VNDirectClient

        # For now, just log
        logger.info(
            "📈 Market data update - placeholder (integrate VNDirect API)")

        return {
            "status": "placeholder",
            "message": "Market data integration pending",
            "duration": (datetime.now() - start_time).total_seconds()
        }

    except Exception as e:
        logger.error(f"❌ Market data update failed: {e}", exc_info=True)
        return {"error": str(e)}


async def cleanup_old_data() -> Dict[str, Any]:
    """
    Clean up old cached data and logs.
    Called weekly on Sunday at 2:00 AM.
    """
    logger.info("🧹 Starting data cleanup...")
    start_time = datetime.now()

    try:
        import redis.asyncio as redis

        redis_client = redis.from_url(settings.REDIS_URL)

        # Get cache expiry from settings
        cache_expiry_days = getattr(settings, 'CACHE_CLEANUP_EXPIRY_DAYS', 7)
        cache_expiry_seconds = cache_expiry_days * 86400

        # Clean old cache entries
        deleted = 0
        async for key in redis_client.scan_iter("rag_cache:*"):
            ttl = await redis_client.ttl(key)
            if ttl == -1:  # No expiry set
                await redis_client.expire(key, cache_expiry_seconds)
                deleted += 1

        await redis_client.close()

        duration = (datetime.now() - start_time).total_seconds()
        logger.info(
            f"🧹 Cleanup complete: {deleted} cache entries updated in {duration:.1f}s")

        return {"cleaned": deleted, "duration": duration}

    except Exception as e:
        logger.error(f"❌ Cleanup failed: {e}", exc_info=True)
        return {"error": str(e)}


async def ingest_knowledge_documents() -> Dict[str, Any]:
    """
    Ingest curated financial knowledge documents into the vector store.

    This job:
    - Reads documents from the mounted knowledge folder (see docker-compose volume)
    - Parses + embeds content
    - Upserts into fin_ed.documents / fin_ed.chunks with versioning + content_hash
    - Rebuilds the vector index if needed
    """
    logger.info("📚 Starting scheduled knowledge documents ingestion...")
    start_time = datetime.now()

    try:
        # We import inside the function so that the main app can start
        # even if ingestion dependencies are heavy or optional.
        from scripts.ingest_knowledge_docs import ingest_documents

        await ingest_documents()

        duration = (datetime.now() - start_time).total_seconds()
        logger.info(f"📚 Knowledge ingestion job completed in {duration:.1f}s")
        return {"status": "ok", "duration": duration}

    except Exception as e:
        duration = (datetime.now() - start_time).total_seconds()
        logger.error(
            f"❌ Knowledge ingestion job failed after {duration:.1f}s: {e}", exc_info=True)
        return {"error": str(e), "duration": duration}


async def health_check() -> Dict[str, Any]:
    """
    Perform system health check.
    Called every 30 minutes.
    """
    from app.core.retrieval.pgvector_store import PgVectorStore

    health = {
        "timestamp": datetime.now().isoformat(),
        "services": {}
    }

    # Check database
    try:
        from app.core.retrieval.pgvector_store import create_pgvector_store_from_settings
        store = create_pgvector_store_from_settings(
            settings.get_asyncpg_url(), settings)
        await store.connect()
        doc_count = await store.get_document_count() if hasattr(store, 'get_document_count') else -1
        await store.close()
        health["services"]["database"] = {
            "status": "ok", "documents": doc_count}
    except Exception as e:
        health["services"]["database"] = {"status": "error", "error": str(e)}

    # Check Redis
    try:
        import redis.asyncio as redis
        r = redis.from_url(settings.REDIS_URL)
        await r.ping()
        await r.close()
        health["services"]["redis"] = {"status": "ok"}
    except Exception as e:
        health["services"]["redis"] = {"status": "error", "error": str(e)}

    logger.debug(f"Health check: {health}")
    return health


def init_scheduler() -> Optional["AsyncIOScheduler"]:
    """Initialize and start the scheduler with all jobs."""
    global scheduler

    if not _APSCHEDULER_AVAILABLE:
        logger.warning(
            "⚠️ APScheduler is not installed; scheduler is disabled in this runtime.")
        scheduler = None
        return None

    if scheduler is not None:
        logger.warning("Scheduler already initialized")
        return scheduler

    # Get timezone from settings
    scheduler_timezone = getattr(
        settings, 'SCHEDULER_TIMEZONE', 'Asia/Ho_Chi_Minh')
    scheduler = AsyncIOScheduler(timezone=scheduler_timezone)

    # Get scheduler config from settings with defaults
    news_crawl_hours = getattr(settings, 'NEWS_CRAWL_HOURS', '0,6,12,18')
    news_crawl_minute = getattr(settings, 'NEWS_CRAWL_MINUTE', 5)
    market_update_hour = getattr(settings, 'MARKET_UPDATE_HOUR', 9)
    market_update_minute = getattr(settings, 'MARKET_UPDATE_MINUTE', 15)
    cleanup_day = getattr(settings, 'CLEANUP_DAY', 'sun')
    cleanup_hour = getattr(settings, 'CLEANUP_HOUR', 2)
    cleanup_minute = getattr(settings, 'CLEANUP_MINUTE', 0)
    health_check_interval = getattr(
        settings, 'HEALTH_CHECK_INTERVAL_MINUTES', 30)

    # Knowledge ingestion schedule (docs in /knowledge mounted by docker-compose)
    knowledge_enabled = getattr(settings, 'KNOWLEDGE_INGEST_ENABLED', True)
    knowledge_hours = getattr(settings, 'KNOWLEDGE_INGEST_HOURS', '3')
    knowledge_minute = getattr(settings, 'KNOWLEDGE_INGEST_MINUTE', 10)
    knowledge_day_of_week = getattr(
        settings, 'KNOWLEDGE_INGEST_DAY_OF_WEEK', '*')

    # Crawl financial news (configurable schedule)
    scheduler.add_job(
        crawl_financial_news,
        CronTrigger(hour=news_crawl_hours, minute=news_crawl_minute),
        id="crawl_news",
        name="Crawl Financial News",
        replace_existing=True,
        max_instances=1,
    )

    # Update market data (configurable schedule)
    scheduler.add_job(
        update_market_data,
        CronTrigger(hour=market_update_hour, minute=market_update_minute),
        id="update_market",
        name="Update Market Data",
        replace_existing=True,
        max_instances=1,
    )

    # Cleanup old data (configurable schedule)
    scheduler.add_job(
        cleanup_old_data,
        CronTrigger(day_of_week=cleanup_day,
                    hour=cleanup_hour, minute=cleanup_minute),
        id="cleanup_data",
        name="Cleanup Old Data",
        replace_existing=True,
        max_instances=1,
    )

    # Ingest curated financial knowledge documents (configurable schedule)
    if knowledge_enabled:
        scheduler.add_job(
            ingest_knowledge_documents,
            CronTrigger(
                day_of_week=knowledge_day_of_week,
                hour=knowledge_hours,
                minute=knowledge_minute,
            ),
            id="ingest_knowledge_docs",
            name="Ingest Financial Knowledge Documents",
            replace_existing=True,
            max_instances=1,
        )
        logger.info(
            "📚 Knowledge ingestion scheduler enabled "
            f"(day_of_week={knowledge_day_of_week}, hour={knowledge_hours}, minute={knowledge_minute})"
        )

    # Health check (configurable interval)
    scheduler.add_job(
        health_check,
        IntervalTrigger(minutes=health_check_interval),
        id="health_check",
        name="System Health Check",
        replace_existing=True,
        max_instances=1,
    )

    scheduler.start()

    logger.info("✅ Fin-Ed Scheduler started with jobs:")
    for job in scheduler.get_jobs():
        logger.info(f"   - {job.name}: {job.trigger}")

    return scheduler


def shutdown_scheduler():
    """Shutdown the scheduler gracefully."""
    global scheduler

    if not _APSCHEDULER_AVAILABLE:
        # Nothing to shutdown if dependency isn't present.
        scheduler = None
        return

    if scheduler is not None:
        scheduler.shutdown(wait=True)
        scheduler = None
        logger.info("✅ Scheduler shutdown complete")


def get_scheduler() -> Optional["AsyncIOScheduler"]:
    """Get the scheduler instance."""
    return scheduler


async def run_job_now(job_id: str) -> Dict[str, Any]:
    """
    Manually trigger a job to run immediately.

    Args:
        job_id: Job identifier

    Returns:
        Job execution result
    """
    job_functions = {
        "crawl_news": crawl_financial_news,
        "update_market": update_market_data,
        "cleanup_data": cleanup_old_data,
        "health_check": health_check,
    }

    if job_id not in job_functions:
        raise ValueError(
            f"Unknown job: {job_id}. Available: {list(job_functions.keys())}")

    logger.info(f"🚀 Manually triggering job: {job_id}")
    return await job_functions[job_id]()


def get_job_status() -> Dict[str, Any]:
    """Get status of all scheduled jobs."""
    if scheduler is None:
        return {"status": "not_initialized", "jobs": []}

    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run": str(job.next_run_time) if job.next_run_time else None,
            "trigger": str(job.trigger),
        })

    return {
        "status": "running" if scheduler.running else "stopped",
        "timezone": str(scheduler.timezone),
        "jobs": jobs,
    }
