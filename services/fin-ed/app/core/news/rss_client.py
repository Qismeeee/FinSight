"""
RSS client for fetching Vietnamese financial news articles.
Supports multiple news sources with rate limiting and error handling.
"""

import asyncio
import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional
from email.utils import parsedate_to_datetime

import httpx

logger = logging.getLogger(__name__)

NEWS_SOURCES: Dict[str, Dict] = {
    # ==========================================
    # Vietnamese Sources (Nguồn Việt Nam)
    # ==========================================
    "vnexpress_business": {
        "rss_url": "https://vnexpress.net/rss/kinh-doanh.rss",
        "category": "business",
        "name": "VnExpress Kinh Doanh",
        "language": "vi",
    },
    "vnexpress_stock": {
        "rss_url": "https://vnexpress.net/rss/chung-khoan.rss",
        "category": "stock_market",
        "name": "VnExpress Chứng Khoán",
        "language": "vi",
    },
    "cafef_stock": {
        "rss_url": "https://cafef.vn/rss/thi-truong-chung-khoan.rss",
        "category": "stock_market",
        "name": "CafeF Thị Trường Chứng Khoán",
        "language": "vi",
    },
    "cafef_finance": {
        "rss_url": "https://cafef.vn/rss/tai-chinh-ngan-hang.rss",
        "category": "finance",
        "name": "CafeF Tài Chính Ngân Hàng",
        "language": "vi",
    },
    "tinnhanhchungkhoan": {
        "rss_url": "https://www.tinnhanhchungkhoan.vn/rss/home.rss",
        "category": "stock_market",
        "name": "Tin Nhanh Chứng Khoán",
        "language": "vi",
    },
    "ndh_stock": {
        "rss_url": "https://ndh.vn/rss/chung-khoan.rss",
        "category": "stock_market",
        "name": "NDH Chứng Khoán",
        "language": "vi",
    },
    # ==========================================
    # International Sources (Nguồn Quốc Tế)
    # ==========================================
    "bloomberg_markets": {
        "rss_url": "https://feeds.bloomberg.com/markets/news.rss",
        "category": "global_markets",
        "name": "Bloomberg Markets",
        "language": "en",
    },
    "cnbc_finance": {
        "rss_url": "https://www.cnbc.com/id/10000664/device/rss/rss.html",
        "category": "finance",
        "name": "CNBC Finance",
        "language": "en",
    },
    "cnbc_world_markets": {
        "rss_url": "https://www.cnbc.com/id/100727362/device/rss/rss.html",
        "category": "global_markets",
        "name": "CNBC World Markets",
        "language": "en",
    },
    "marketwatch_topstories": {
        "rss_url": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        "category": "global_markets",
        "name": "MarketWatch Top Stories",
        "language": "en",
    },
    "investing_news": {
        "rss_url": "https://www.investing.com/rss/news.rss",
        "category": "global_markets",
        "name": "Investing.com News",
        "language": "en",
    },
    "yahoo_finance": {
        "rss_url": "https://finance.yahoo.com/news/rssindex",
        "category": "finance",
        "name": "Yahoo Finance",
        "language": "en",
    },
}


@dataclass
class RawArticle:
    """Raw article data from RSS feed."""
    
    url: str
    title: str
    description: str
    content: str = ""
    published_date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = ""
    category: str = ""
    author: Optional[str] = None
    image_url: Optional[str] = None
    source_key: str = ""  # Key in NEWS_SOURCES dict for lookup
    language: str = "vi"  # Language code: 'vi' or 'en'
    
    def __hash__(self):
        return hash(self.url)
    
    def __eq__(self, other):
        if isinstance(other, RawArticle):
            return self.url == other.url
        return False


class RSSClient:
    """
    RSS client for fetching articles from Vietnamese financial news sources.
    
    Features:
    - Async HTTP requests with httpx
    - Rate limiting between requests
    - Error handling and retries
    - Multiple source support
    """
    
    def __init__(
        self,
        request_delay: float = 1.0,
        timeout: float = 30.0,
        max_retries: int = 3,
    ):
        self.request_delay = request_delay
        self.timeout = timeout
        self.max_retries = max_retries
        self._last_request_time: Dict[str, float] = {}
        
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/rss+xml, application/xml, text/xml, */*",
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        }
    
    async def _rate_limit(self, source: str):
        """Apply rate limiting per source."""
        import time
        
        now = time.time()
        last_time = self._last_request_time.get(source, 0)
        elapsed = now - last_time
        
        if elapsed < self.request_delay:
            await asyncio.sleep(self.request_delay - elapsed)
        
        self._last_request_time[source] = time.time()
    
    async def fetch_rss(self, source: str) -> Optional[str]:
        """
        Fetch RSS feed content from a source.
        
        Args:
            source: Source key from NEWS_SOURCES
            
        Returns:
            RSS XML content or None if failed
        """
        if source not in NEWS_SOURCES:
            logger.error(f"Unknown news source: {source}")
            return None
        
        source_config = NEWS_SOURCES[source]
        rss_url = source_config["rss_url"]
        
        await self._rate_limit(source)
        
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout,
                    follow_redirects=True,
                ) as client:
                    response = await client.get(rss_url, headers=self.headers)
                    response.raise_for_status()
                    
                    logger.info(f"Fetched RSS from {source}: {len(response.text)} bytes")
                    return response.text
                    
            except httpx.TimeoutException:
                logger.warning(f"Timeout fetching {source} (attempt {attempt + 1}/{self.max_retries})")
            except httpx.HTTPStatusError as e:
                logger.warning(f"HTTP error {e.response.status_code} for {source}")
                break
            except Exception as e:
                logger.error(f"Error fetching {source}: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
        
        return None
    
    def _parse_rss(self, xml_content: str, source: str) -> List[RawArticle]:
        """
        Parse RSS XML content into RawArticle objects.
        
        Args:
            xml_content: Raw RSS XML string
            source: Source key for metadata
            
        Returns:
            List of RawArticle objects
        """
        articles = []
        source_config = NEWS_SOURCES.get(source, {})
        
        try:
            root = ET.fromstring(xml_content)
            
            channel = root.find("channel")
            if channel is None:
                channel = root
            
            items = channel.findall("item") or root.findall(".//item")
            
            for item in items:
                try:
                    title = item.findtext("title", "").strip()
                    link = item.findtext("link", "").strip()
                    description = item.findtext("description", "").strip()
                    
                    if not link or not title:
                        continue
                    
                    pub_date_str = item.findtext("pubDate", "")
                    published_date = self._parse_date(pub_date_str)
                    
                    author = item.findtext("author") or item.findtext("dc:creator")
                    
                    image_url = None
                    enclosure = item.find("enclosure")
                    if enclosure is not None and enclosure.get("type", "").startswith("image"):
                        image_url = enclosure.get("url")
                    
                    article = RawArticle(
                        url=link,
                        title=title,
                        description=self._clean_html(description),
                        published_date=published_date,
                        source=source_config.get("name", source),
                        category=source_config.get("category", "general"),
                        author=author,
                        image_url=image_url,
                        source_key=source,
                        language=source_config.get("language", "vi"),
                    )
                    articles.append(article)
                    
                except Exception as e:
                    logger.warning(f"Error parsing RSS item: {e}")
                    continue
                    
        except ET.ParseError as e:
            logger.error(f"XML parse error for {source}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error parsing RSS for {source}: {e}")
        
        logger.info(f"Parsed {len(articles)} articles from {source}")
        return articles
    
    def _parse_date(self, date_str: str) -> datetime:
        """Parse various date formats from RSS feeds. Always returns UTC-aware datetime."""
        if not date_str:
            return datetime.now(timezone.utc)
        
        # 1) Try RFC 2822 / email-style dates first
        try:
            dt = parsedate_to_datetime(date_str)
            if dt is not None:
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                else:
                    dt = dt.astimezone(timezone.utc)
                return dt
        except Exception:
            pass
        
        # 2) Try common explicit formats
        formats = [
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%d %H:%M:%S",
            "%d/%m/%Y %H:%M",
            "%d-%m-%Y %H:%M:%S",
        ]
        
        for fmt in formats:
            try:
                dt = datetime.strptime(date_str.strip(), fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                else:
                    dt = dt.astimezone(timezone.utc)
                return dt
            except ValueError:
                continue
        
        return datetime.now(timezone.utc)
    
    def _clean_html(self, html: str) -> str:
        """Remove HTML tags and clean text."""
        import re
        
        text = re.sub(r"<!\[CDATA\[|\]\]>", "", html)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"&nbsp;", " ", text)
        text = re.sub(r"&amp;", "&", text)
        text = re.sub(r"&lt;", "<", text)
        text = re.sub(r"&gt;", ">", text)
        text = re.sub(r"&quot;", '"', text)
        text = re.sub(r"\s+", " ", text)
        
        return text.strip()
    
    async def fetch_articles(
        self,
        source: str,
        limit: int = 20,
    ) -> List[RawArticle]:
        """
        Fetch articles from a news source.
        
        Args:
            source: Source key from NEWS_SOURCES
            limit: Maximum number of articles to return
            
        Returns:
            List of RawArticle objects
        """
        xml_content = await self.fetch_rss(source)
        
        if not xml_content:
            return []
        
        articles = self._parse_rss(xml_content, source)
        return articles[:limit]
    
    async def fetch_all_sources(
        self,
        sources: Optional[List[str]] = None,
        limit_per_source: int = 20,
    ) -> List[RawArticle]:
        """
        Fetch articles from multiple sources.
        
        Args:
            sources: List of source keys (defaults to all sources)
            limit_per_source: Maximum articles per source
            
        Returns:
            Combined list of RawArticle objects (deduplicated by URL)
        """
        if sources is None:
            sources = list(NEWS_SOURCES.keys())
        
        all_articles: Dict[str, RawArticle] = {}
        
        for source in sources:
            try:
                articles = await self.fetch_articles(source, limit_per_source)
                for article in articles:
                    if article.url not in all_articles:
                        all_articles[article.url] = article
            except Exception as e:
                logger.error(f"Error fetching from {source}: {e}")
                continue
        
        result = list(all_articles.values())
        result.sort(key=lambda a: a.published_date, reverse=True)
        
        logger.info(f"Fetched {len(result)} unique articles from {len(sources)} sources")
        return result
    
    async def fetch_full_content(self, article: RawArticle) -> str:
        """
        Fetch full article content from URL.
        
        Args:
            article: RawArticle with URL to fetch
            
        Returns:
            Full article text content
        """
        await self._rate_limit(article.source)
        
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
            ) as client:
                response = await client.get(article.url, headers=self.headers)
                response.raise_for_status()
                return response.text
                
        except Exception as e:
            logger.warning(f"Failed to fetch full content for {article.url}: {e}")
            return ""
    
    def get_available_sources(self) -> Dict[str, Dict]:
        """Get all available news sources with their configuration."""
        return NEWS_SOURCES.copy()
    
    @staticmethod
    def get_sources_by_language(language: str) -> List[str]:
        """Get source keys filtered by language.
        
        Args:
            language: Language code ('vi', 'en', or 'all')
            
        Returns:
            List of source keys matching the language
        """
        if language == "all":
            return list(NEWS_SOURCES.keys())
        return [k for k, v in NEWS_SOURCES.items() if v.get("language") == language]
    
    @staticmethod
    def get_vietnamese_sources() -> List[str]:
        """Get all Vietnamese news source keys."""
        return RSSClient.get_sources_by_language("vi")
    
    @staticmethod
    def get_international_sources() -> List[str]:
        """Get all international (English) news source keys."""
        return RSSClient.get_sources_by_language("en")
