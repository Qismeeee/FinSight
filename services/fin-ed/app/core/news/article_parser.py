"""
Article parsing and chunking for Vietnamese financial news.
Extracts main content from HTML and prepares articles for RAG ingestion.
"""

import logging
import re
from typing import List, Optional
from dataclasses import dataclass

from .rss_client import RawArticle

logger = logging.getLogger(__name__)


@dataclass
class ParsedArticle:
    """Article after parsing and processing."""
    
    url: str
    title: str
    content: str
    summary: str
    chunks: List[str]
    published_date: str
    source: str
    category: str
    author: Optional[str]
    word_count: int


class ArticleParser:
    """
    Parser for Vietnamese news articles.
    
    Features:
    - HTML content extraction (main article body)
    - Text cleaning and normalization
    - Chunking for embedding with metadata prefix
    - LLM-based summarization (optional)
    """
    
    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 100,
        min_content_length: int = 100,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_content_length = min_content_length
        
        self._content_selectors = [
            r'class="[^"]*article[^"]*content[^"]*"',
            r'class="[^"]*fck_detail[^"]*"',
            r'class="[^"]*detail-content[^"]*"',
            r'class="[^"]*post-content[^"]*"',
            r'class="[^"]*entry-content[^"]*"',
            r'itemprop="articleBody"',
        ]
        
        self._noise_patterns = [
            r'<script[^>]*>.*?</script>',
            r'<style[^>]*>.*?</style>',
            r'<iframe[^>]*>.*?</iframe>',
            r'<nav[^>]*>.*?</nav>',
            r'<header[^>]*>.*?</header>',
            r'<footer[^>]*>.*?</footer>',
            r'<aside[^>]*>.*?</aside>',
            r'<!--.*?-->',
            r'<div[^>]*class="[^"]*(?:related|social|share|comment|ad|banner)[^"]*"[^>]*>.*?</div>',
        ]
    
    def parse_html(self, html: str) -> str:
        """
        Extract main article content from HTML.
        
        Args:
            html: Raw HTML string
            
        Returns:
            Cleaned text content
        """
        if not html:
            return ""
        
        for pattern in self._noise_patterns:
            html = re.sub(pattern, "", html, flags=re.DOTALL | re.IGNORECASE)
        
        content = html
        for selector in self._content_selectors:
            match = re.search(
                rf'<(?:div|article)[^>]*{selector}[^>]*>(.*?)</(?:div|article)>',
                html,
                flags=re.DOTALL | re.IGNORECASE
            )
            if match:
                content = match.group(1)
                break
        
        paragraphs = re.findall(r'<p[^>]*>(.*?)</p>', content, flags=re.DOTALL | re.IGNORECASE)
        if paragraphs:
            content = "\n\n".join(paragraphs)
        
        content = self._clean_text(content)
        
        return content
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize text content."""
        text = re.sub(r'<[^>]+>', ' ', text)
        
        html_entities = {
            '&nbsp;': ' ',
            '&amp;': '&',
            '&lt;': '<',
            '&gt;': '>',
            '&quot;': '"',
            '&apos;': "'",
            '&#39;': "'",
            '&#x27;': "'",
            '&ldquo;': '"',
            '&rdquo;': '"',
            '&lsquo;': "'",
            '&rsquo;': "'",
            '&mdash;': '—',
            '&ndash;': '–',
            '&hellip;': '…',
        }
        for entity, char in html_entities.items():
            text = text.replace(entity, char)
        
        text = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), text)
        text = re.sub(r'&#x([0-9a-fA-F]+);', lambda m: chr(int(m.group(1), 16)), text)
        
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = '\n'.join(line.strip() for line in text.split('\n'))
        
        return text.strip()
    
    def _build_metadata_prefix(self, article: RawArticle, language: str = "vi") -> str:
        """
        Build a concise metadata line to embed into every chunk.
        Helps both dense retrieval and FTS match on metadata tokens.
        
        Args:
            article: RawArticle with metadata
            language: Language code ('vi' or 'en')
            
        Returns:
            Metadata prefix string or empty string
        """
        parts = []
        
        if article.source:
            label = "Nguồn" if language == "vi" else "Source"
            parts.append(f"{label}: {article.source}")
        
        if article.published_date:
            date_str = article.published_date.strftime("%d/%m/%Y")
            label = "Ngày" if language == "vi" else "Date"
            parts.append(f"{label}: {date_str}")
        
        if article.category:
            label = "Danh mục" if language == "vi" else "Category"
            parts.append(f"{label}: {article.category}")
        
        if not parts:
            return ""
        
        return "[" + " | ".join(parts) + "]\n\n"
    
    def chunk_text(self, text: str) -> List[str]:
        """
        Split text into overlapping chunks for embedding.
        
        Uses sentence boundaries when possible to maintain coherence.
        
        Args:
            text: Full article text
            
        Returns:
            List of text chunks
        """
        if not text or len(text) < self.min_content_length:
            return [text] if text else []
        
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        chunks = []
        current_chunk = []
        current_length = 0
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            sentence_length = len(sentence)
            
            if current_length + sentence_length > self.chunk_size and current_chunk:
                chunk_text = ' '.join(current_chunk)
                chunks.append(chunk_text)
                
                overlap_text = ''
                overlap_length = 0
                for s in reversed(current_chunk):
                    if overlap_length + len(s) > self.chunk_overlap:
                        break
                    overlap_text = s + ' ' + overlap_text
                    overlap_length += len(s) + 1
                
                current_chunk = [overlap_text.strip()] if overlap_text.strip() else []
                current_length = len(overlap_text)
            
            current_chunk.append(sentence)
            current_length += sentence_length + 1
        
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            if chunk_text not in chunks:
                chunks.append(chunk_text)
        
        return chunks
    
    def chunk_article(
        self,
        article: RawArticle,
        include_metadata: bool = True,
    ) -> List[str]:
        """
        Chunk an article for RAG ingestion with metadata embedded in ALL chunks.
        
        This ensures both dense retrieval and FTS can match on metadata tokens
        like source name, date, category for any chunk, not just the first.
        
        Args:
            article: RawArticle to chunk
            include_metadata: Whether to embed metadata in chunks
            
        Returns:
            List of text chunks with metadata prefix
        """
        content = article.content or article.description
        
        if not content:
            return []
        
        base_chunks = self.chunk_text(content)
        
        if not include_metadata or not base_chunks:
            return base_chunks
        
        language = getattr(article, 'language', 'vi') or 'vi'
        
        title_line = ""
        if article.title:
            label = "Tiêu đề" if language == "vi" else "Title"
            title_line = f"{label}: {article.title}\n"
        
        meta_prefix = self._build_metadata_prefix(article, language)
        prefix = title_line + meta_prefix
        
        if not prefix:
            return base_chunks
        
        return [prefix + chunk for chunk in base_chunks]
    
    async def parse_article(
        self,
        article: RawArticle,
        html_content: Optional[str] = None,
    ) -> ParsedArticle:
        """
        Fully parse and process an article with metadata-enriched chunks.
        
        Args:
            article: RawArticle from RSS
            html_content: Optional full HTML (if already fetched)
            
        Returns:
            ParsedArticle ready for ingestion with metadata in all chunks
        """
        if html_content:
            content = self.parse_html(html_content)
        else:
            content = article.content or article.description
        
        base_chunks = self.chunk_text(content)
        
        language = getattr(article, 'language', 'vi') or 'vi'
        meta_prefix = self._build_metadata_prefix(article, language)
        
        title_line = ""
        if article.title:
            label = "Tiêu đề" if language == "vi" else "Title"
            title_line = f"{label}: {article.title}\n"
        
        prefix = title_line + meta_prefix
        
        if prefix and base_chunks:
            chunks = [prefix + chunk for chunk in base_chunks]
        else:
            chunks = base_chunks
        
        summary = self._create_excerpt(content, max_length=300)
        
        return ParsedArticle(
            url=article.url,
            title=article.title,
            content=content,
            summary=summary,
            chunks=chunks,
            published_date=article.published_date.isoformat(),
            source=article.source,
            category=article.category,
            author=article.author,
            word_count=len(content.split()),
        )
    
    def _create_excerpt(self, text: str, max_length: int = 300) -> str:
        """Create a short excerpt from text."""
        if len(text) <= max_length:
            return text
        
        excerpt = text[:max_length]
        
        last_period = excerpt.rfind('.')
        last_space = excerpt.rfind(' ')
        
        if last_period > max_length * 0.7:
            return excerpt[:last_period + 1]
        elif last_space > max_length * 0.5:
            return excerpt[:last_space] + '...'
        else:
            return excerpt + '...'
    
    async def generate_summary(
        self,
        article: RawArticle,
        llm_client=None,
    ) -> str:
        """
        Generate LLM-based summary of article.
        
        Args:
            article: Article to summarize
            llm_client: LLM client instance (optional)
            
        Returns:
            Generated summary or fallback excerpt
        """
        if not llm_client:
            return self._create_excerpt(article.content or article.description)
        
        content = article.content or article.description
        if not content or len(content) < 100:
            return content
        
        try:
            prompt = f"""Tóm tắt ngắn gọn bài báo tài chính sau trong 2-3 câu:

Tiêu đề: {article.title}

Nội dung:
{content[:2000]}

Tóm tắt:"""
            
            response = await llm_client.generate(
                prompt=prompt,
                max_tokens=150,
                temperature=0.3,
            )
            
            if response.success:
                return response.answer.strip()
            else:
                return self._create_excerpt(content)
                
        except Exception as e:
            logger.warning(f"Summary generation failed: {e}")
            return self._create_excerpt(content)
