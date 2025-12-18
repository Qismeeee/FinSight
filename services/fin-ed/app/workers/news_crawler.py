"""
News Crawler Worker for Vietnamese financial news.

Fetches articles from RSS feeds, parses content, and ingests into RAG system.
Designed to run as a background task or scheduled job.
"""

import asyncio
import hashlib
import logging
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Set

from app.core.config import settings
from app.core.ingestion import DocumentIngestionService, IngestionResult
from app.core.news.rss_client import RSSClient, RawArticle, NEWS_SOURCES
from app.core.news.article_parser import ArticleParser, ParsedArticle
from app.core.retrieval.pgvector_store import PgVectorStore

logger = logging.getLogger(__name__)


@dataclass
class CrawlStats:
    """Statistics from a crawl run."""
    
    started_at: datetime
    completed_at: Optional[datetime] = None
    sources_crawled: int = 0
    articles_fetched: int = 0
    articles_new: int = 0
    articles_ingested: int = 0
    articles_failed: int = 0
    articles_skipped: int = 0
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
    
    @property
    def duration_sec(self) -> float:
        if self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_sec": round(self.duration_sec, 2),
            "sources_crawled": self.sources_crawled,
            "articles_fetched": self.articles_fetched,
            "articles_new": self.articles_new,
            "articles_ingested": self.articles_ingested,
            "articles_failed": self.articles_failed,
            "articles_skipped": self.articles_skipped,
            "errors": self.errors[:10],
        }


class NewsCrawlerWorker:
    """
    News crawler worker that fetches, parses, and ingests financial news.
    
    Features:
    - Multi-source RSS fetching with rate limiting
    - URL-based deduplication
    - Article parsing and chunking
    - RAG ingestion with proper metadata
    - Comprehensive logging and statistics
    """
    
    def __init__(
        self,
        database_url: Optional[str] = None,
        fetch_full_content: bool = False,
        generate_summaries: bool = False,
    ):
        self.database_url = database_url or settings.get_asyncpg_url()
        self.fetch_full_content = fetch_full_content
        self.generate_summaries = generate_summaries
        
        self.rss_client = RSSClient(
            request_delay=1.5,
            timeout=30.0,
            max_retries=2,
        )
        self.article_parser = ArticleParser(
            chunk_size=500,
            chunk_overlap=100,
        )
        self.ingestion_service = DocumentIngestionService(database_url=self.database_url)
        self.vector_store: Optional[PgVectorStore] = None
        
        self._llm_client = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize services and connections."""
        if self._initialized:
            return
        
        logger.info("Initializing news crawler worker...")
        
        self.vector_store = PgVectorStore(self.database_url)
        await self.vector_store.connect()
        
        await self.ingestion_service.initialize()
        
        if self.generate_summaries:
            try:
                from app.core.llm.client import llm_client
                self._llm_client = llm_client
            except Exception as e:
                logger.warning(f"LLM client not available for summaries: {e}")
        
        self._initialized = True
        logger.info("News crawler worker initialized")
    
    async def close(self):
        """Close connections."""
        if self.vector_store:
            await self.vector_store.close()
        if self.ingestion_service:
            await self.ingestion_service.close()
        self._initialized = False
    
    async def get_existing_urls(self) -> Set[str]:
        """
        Get URLs of articles already in the database.
        
        Returns:
            Set of article URLs already indexed
        """
        if not self.vector_store or not self.vector_store.pool:
            return set()
        
        try:
            async with self.vector_store.pool.acquire() as conn:
                rows = await conn.fetch("""
                    SELECT metadata->>'url' as url
                    FROM fin_ed.documents
                    WHERE source_type = 'news'
                    AND metadata->>'url' IS NOT NULL
                """)
                return {row['url'] for row in rows if row['url']}
        except Exception as e:
            logger.error(f"Error fetching existing URLs: {e}")
            return set()
    
    async def run_crawl(
        self,
        sources: Optional[List[str]] = None,
        max_articles: int = 50,
        skip_existing: bool = True,
    ) -> CrawlStats:
        """
        Run a news crawl job.
        
        Args:
            sources: List of source keys to crawl (defaults to all)
            max_articles: Maximum total articles to process
            skip_existing: Skip articles already in database
            
        Returns:
            CrawlStats with crawl results
        """
        if not self._initialized:
            await self.initialize()
        
        stats = CrawlStats(started_at=datetime.now(timezone.utc))
        
        if sources is None:
            sources = list(NEWS_SOURCES.keys())
        
        stats.sources_crawled = len(sources)
        
        logger.info(f"Starting crawl: {len(sources)} sources, max {max_articles} articles")
        
        try:
            existing_urls = await self.get_existing_urls() if skip_existing else set()
            logger.info(f"Found {len(existing_urls)} existing articles in database")
            
            articles_per_source = max(5, max_articles // len(sources))
            all_articles = await self.rss_client.fetch_all_sources(
                sources=sources,
                limit_per_source=articles_per_source,
            )
            
            stats.articles_fetched = len(all_articles)
            logger.info(f"Fetched {len(all_articles)} articles from RSS feeds")
            
            new_articles = [a for a in all_articles if a.url not in existing_urls]
            stats.articles_new = len(new_articles)
            stats.articles_skipped = len(all_articles) - len(new_articles)
            
            logger.info(f"New articles to process: {len(new_articles)}, skipped: {stats.articles_skipped}")
            
            articles_to_process = new_articles[:max_articles]
            
            for article in articles_to_process:
                try:
                    result = await self.process_article(article)
                    if result.success:
                        stats.articles_ingested += 1
                    else:
                        stats.articles_failed += 1
                        if result.error:
                            stats.errors.append(f"{article.url}: {result.error}")
                except Exception as e:
                    stats.articles_failed += 1
                    stats.errors.append(f"{article.url}: {str(e)}")
                    logger.error(f"Error processing article {article.url}: {e}")
            
        except Exception as e:
            logger.error(f"Crawl failed: {e}", exc_info=True)
            stats.errors.append(f"Crawl error: {str(e)}")
        
        stats.completed_at = datetime.now(timezone.utc)
        
        logger.info(
            f"Crawl completed: {stats.articles_ingested} ingested, "
            f"{stats.articles_failed} failed, {stats.articles_skipped} skipped "
            f"in {stats.duration_sec:.1f}s"
        )
        
        return stats
    
    async def process_article(self, article: RawArticle) -> IngestionResult:
        """
        Process and ingest a single article.
        
        Args:
            article: RawArticle from RSS feed
            
        Returns:
            IngestionResult from ingestion service
        """
        logger.debug(f"Processing article: {article.title[:50]}...")
        
        html_content = None
        if self.fetch_full_content and not article.content:
            html_content = await self.rss_client.fetch_full_content(article)
        
        parsed = await self.article_parser.parse_article(article, html_content)
        
        if not parsed.content or len(parsed.content) < 50:
            return IngestionResult(
                success=False,
                error="Article content too short or empty"
            )
        
        summary = parsed.summary
        if self.generate_summaries and self._llm_client:
            summary = await self.article_parser.generate_summary(article, self._llm_client)
        
        external_id = self._generate_external_id(article.url)
        
        content_for_ingestion = self._prepare_content_for_ingestion(parsed, summary, article.language)
        
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.txt',
            delete=False,
            encoding='utf-8',
        ) as f:
            f.write(content_for_ingestion)
            temp_path = f.name
        
        try:
            metadata = {
                "source_type": "news",
                "news_source": article.source,
                "category": article.category,
                "published_date": article.published_date.isoformat(),
                "url": article.url,
                "author": article.author,
                "summary": summary,
                "word_count": parsed.word_count,
                "language": article.language,
                "source_key": article.source_key,
            }
            
            result = await self.ingestion_service.ingest_document(
                file_path=temp_path,
                external_id=external_id,
                source_type="news",
                title=article.title,
                metadata=metadata,
            )
            
            if result.success:
                logger.info(f"Ingested article: {article.title[:50]}... ({result.total_chunks} chunks)")
            else:
                logger.warning(f"Failed to ingest article: {result.error}")
            
            return result
            
        finally:
            Path(temp_path).unlink(missing_ok=True)
    
    def _generate_external_id(self, url: str) -> str:
        """Generate unique external_id from URL."""
        url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
        return f"news_{url_hash}"
    
    def _prepare_content_for_ingestion(
        self,
        parsed: ParsedArticle,
        summary: str,
        language: str = "vi",
    ) -> str:
        """Prepare article content for text file ingestion."""
        if language == "en":
            lines = [
                f"# {parsed.title}",
                "",
                f"**Source:** {parsed.source}",
                f"**Published:** {parsed.published_date}",
                f"**Category:** {parsed.category}",
            ]
            if parsed.author:
                lines.append(f"**Author:** {parsed.author}")
            lines.extend([
                "",
                "## Summary",
                summary,
                "",
                "## Content",
                parsed.content,
            ])
        else:
            lines = [
                f"# {parsed.title}",
                "",
                f"**Nguồn:** {parsed.source}",
                f"**Ngày đăng:** {parsed.published_date}",
                f"**Danh mục:** {parsed.category}",
            ]
            if parsed.author:
                lines.append(f"**Tác giả:** {parsed.author}")
            lines.extend([
                "",
                "## Tóm tắt",
                summary,
                "",
                "## Nội dung",
                parsed.content,
            ])
        
        return "\n".join(lines)
    
    async def run_scheduled_crawl(
        self,
        interval_minutes: int = 60,
        sources: Optional[List[str]] = None,
        max_articles: int = 30,
    ):
        """
        Run continuous scheduled crawls.
        
        Args:
            interval_minutes: Minutes between crawl runs
            sources: Sources to crawl
            max_articles: Max articles per run
        """
        logger.info(f"Starting scheduled crawl every {interval_minutes} minutes")
        
        while True:
            try:
                stats = await self.run_crawl(
                    sources=sources,
                    max_articles=max_articles,
                )
                logger.info(f"Scheduled crawl completed: {stats.to_dict()}")
                
            except Exception as e:
                logger.error(f"Scheduled crawl error: {e}", exc_info=True)
            
            await asyncio.sleep(interval_minutes * 60)


async def run_news_crawl(
    sources: Optional[List[str]] = None,
    max_articles: int = 50,
) -> Dict[str, Any]:
    """
    Convenience function to run a one-time news crawl.
    
    Args:
        sources: List of source keys (defaults to all)
        max_articles: Maximum articles to process
        
    Returns:
        Crawl statistics dictionary
    """
    worker = NewsCrawlerWorker()
    try:
        await worker.initialize()
        stats = await worker.run_crawl(
            sources=sources,
            max_articles=max_articles,
        )
        return stats.to_dict()
    finally:
        await worker.close()


if __name__ == "__main__":
    import sys
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    
    max_articles = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    
    asyncio.run(run_news_crawl(max_articles=max_articles))
