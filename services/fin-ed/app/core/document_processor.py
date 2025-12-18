import fitz  # PyMuPDF
import logging
import os
from typing import Dict, List, Tuple
from pathlib import Path
from .retrieval.utils import (
    clean_vietnamese_text,
    split_vietnamese_sentences,
    normalize_whitespace,
    remove_headers_footers,
    is_valid_chunk,
    estimate_tokens
)

logger = logging.getLogger(__name__)


class PdfDocumentProcessor:
    """
    PDF document processor with semantic chunking for Vietnamese content.
    Extracts text, cleans it, and creates semantically meaningful chunks.
    """
    
    def __init__(
        self,
        target_tokens: int = 400,
        min_tokens: int = 150,
        max_tokens: int = 512,
        overlap_tokens: int = 60
    ):
        """
        Initialize PDF processor.
        
        Args:
            target_tokens: Target tokens per chunk
            min_tokens: Minimum tokens per chunk
            max_tokens: Maximum tokens per chunk
            overlap_tokens: Token overlap between chunks
        """
        self.target_tokens = target_tokens
        self.min_tokens = min_tokens
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
    
    def process(self, file_path: str) -> Tuple[Dict, List[Tuple[str, Dict]]]:
        """
        Process PDF file and extract document metadata + chunks.
        
        Args:
            file_path: Path to PDF file
        
        Returns:
            Tuple of (doc_metadata, chunks_with_metadata)
            - doc_metadata: Dict with title, file info, etc.
            - chunks_with_metadata: List of (chunk_text, chunk_metadata) tuples
        
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file is not a valid PDF
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        if not file_path.lower().endswith('.pdf'):
            raise ValueError(f"File is not a PDF: {file_path}")
        
        logger.info(f"Processing PDF: {file_path}")
        
        # Open PDF
        try:
            doc = fitz.open(file_path)
        except Exception as e:
            raise ValueError(f"Failed to open PDF: {e}")
        
        # Extract document metadata
        doc_metadata = self._extract_document_metadata(doc, file_path)
        
        # Extract text from all pages
        page_texts = self._extract_page_texts(doc)
        
        # Create chunks with semantic splitting
        chunks_with_metadata = self._create_chunks(page_texts, doc_metadata)
        
        doc.close()
        
        logger.info(
            f"✅ Processed {doc_metadata['title']}: "
            f"{doc_metadata['total_pages']} pages → {len(chunks_with_metadata)} chunks"
        )
        
        return doc_metadata, chunks_with_metadata
    
    def _extract_document_metadata(self, doc: fitz.Document, file_path: str) -> Dict:
        """Extract document-level metadata"""
        file_path_obj = Path(file_path)
        
        # Get PDF metadata
        pdf_meta = doc.metadata or {}
        title = pdf_meta.get('title', '').strip()
        
        # Fallback to filename if no title
        if not title:
            title = file_path_obj.stem
        
        return {
            'external_id': file_path_obj.stem,  # Unique ID from filename
            'title': title,
            'file_path': str(file_path),
            'file_type': 'pdf',
            'file_size': file_path_obj.stat().st_size,
            'total_pages': doc.page_count,
            'metadata': {
                'author': pdf_meta.get('author', ''),
                'subject': pdf_meta.get('subject', ''),
                'creator': pdf_meta.get('creator', ''),
                'producer': pdf_meta.get('producer', ''),
                'creation_date': pdf_meta.get('creationDate', ''),
            }
        }
    
    def _extract_page_texts(self, doc: fitz.Document) -> List[Tuple[int, str]]:
        """
        Extract text from each page with cleaning.
        
        Returns:
            List of (page_number, cleaned_text) tuples
        """
        page_texts = []
        
        for page_num in range(doc.page_count):
            page = doc[page_num]
            
            # Extract text with layout preservation
            text = page.get_text("text")
            
            # Skip empty pages
            if len(text.strip()) < 100:
                logger.debug(f"Skipping page {page_num + 1} (too short: {len(text)} chars)")
                continue
            
            # Clean text
            text = remove_headers_footers(text, page_num)
            text = clean_vietnamese_text(text)
            text = normalize_whitespace(text)
            
            if text.strip():
                page_texts.append((page_num + 1, text))  # 1-indexed page numbers
        
        return page_texts
    
    def _create_chunks(
        self,
        page_texts: List[Tuple[int, str]],
        doc_metadata: Dict
    ) -> List[Tuple[str, Dict]]:
        """
        Create semantically meaningful chunks from page texts.
        
        Args:
            page_texts: List of (page_number, text) tuples
            doc_metadata: Document metadata
        
        Returns:
            List of (chunk_text, chunk_metadata) tuples
        """
        all_chunks = []
        chunk_index = 0
        
        # Track overlap buffer from previous page
        overlap_buffer = []
        
        for page_num, page_text in page_texts:
            # Split into sentences
            sentences = split_vietnamese_sentences(page_text)
            
            if not sentences:
                continue
            
            # Add overlap from previous page
            if overlap_buffer:
                sentences = overlap_buffer + sentences
                overlap_buffer = []
            
            # Create chunks from sentences
            page_chunks = self._chunk_sentences(
                sentences,
                page_num,
                chunk_index,
                doc_metadata
            )
            
            # Store overlap sentences for next page
            if page_chunks:
                last_chunk_text = page_chunks[-1][0]
                last_sentences = split_vietnamese_sentences(last_chunk_text)
                
                # Calculate how many sentences to keep for overlap
                overlap_token_count = 0
                overlap_sentences = []
                
                for sent in reversed(last_sentences):
                    sent_tokens = estimate_tokens(sent)
                    if overlap_token_count + sent_tokens <= self.overlap_tokens:
                        overlap_sentences.insert(0, sent)
                        overlap_token_count += sent_tokens
                    else:
                        break
                
                overlap_buffer = overlap_sentences
            
            all_chunks.extend(page_chunks)
            chunk_index += len(page_chunks)
        
        # Filter invalid chunks
        valid_chunks = [
            (text, meta) for text, meta in all_chunks
            if is_valid_chunk(text)
        ]
        
        logger.info(f"Created {len(valid_chunks)}/{len(all_chunks)} valid chunks")
        
        return valid_chunks
    
    def _chunk_sentences(
        self,
        sentences: List[str],
        page_num: int,
        start_chunk_index: int,
        doc_metadata: Dict
    ) -> List[Tuple[str, Dict]]:
        """
        Group sentences into chunks with target token count.
        
        Args:
            sentences: List of sentence strings
            page_num: Current page number
            start_chunk_index: Starting chunk index
            doc_metadata: Document metadata
        
        Returns:
            List of (chunk_text, chunk_metadata) tuples
        """
        chunks = []
        current_chunk = []
        current_tokens = 0
        chunk_index = start_chunk_index
        
        for sentence in sentences:
            sent_tokens = estimate_tokens(sentence)
            
            # If adding this sentence exceeds max, finalize current chunk
            if current_chunk and current_tokens + sent_tokens > self.max_tokens:
                # Finalize current chunk
                chunk_text = ' '.join(current_chunk)
                chunk_meta = {
                    'file_name': doc_metadata['title'],
                    'page_number': page_num,
                    'chunk_index': chunk_index,
                    'total_pages': doc_metadata['total_pages'],
                    'token_count': current_tokens
                }
                chunks.append((chunk_text, chunk_meta))
                
                # Start new chunk with overlap
                # Keep last few sentences for context
                overlap_sentences = []
                overlap_tokens = 0
                
                for sent in reversed(current_chunk):
                    sent_tokens_calc = estimate_tokens(sent)
                    if overlap_tokens + sent_tokens_calc <= self.overlap_tokens:
                        overlap_sentences.insert(0, sent)
                        overlap_tokens += sent_tokens_calc
                    else:
                        break
                
                current_chunk = overlap_sentences
                current_tokens = overlap_tokens
                chunk_index += 1
            
            # Add sentence to current chunk
            current_chunk.append(sentence)
            current_tokens += sent_tokens
            
            # If we've reached target size and have minimum content, finalize
            if current_tokens >= self.target_tokens and current_tokens >= self.min_tokens:
                chunk_text = ' '.join(current_chunk)
                chunk_meta = {
                    'file_name': doc_metadata['title'],
                    'page_number': page_num,
                    'chunk_index': chunk_index,
                    'total_pages': doc_metadata['total_pages'],
                    'token_count': current_tokens
                }
                chunks.append((chunk_text, chunk_meta))
                
                # Start new chunk with overlap
                overlap_sentences = []
                overlap_tokens = 0
                
                for sent in reversed(current_chunk):
                    sent_tokens_calc = estimate_tokens(sent)
                    if overlap_tokens + sent_tokens_calc <= self.overlap_tokens:
                        overlap_sentences.insert(0, sent)
                        overlap_tokens += sent_tokens_calc
                    else:
                        break
                
                current_chunk = overlap_sentences
                current_tokens = overlap_tokens
                chunk_index += 1
        
        # Handle remaining sentences
        if current_chunk and current_tokens >= self.min_tokens:
            chunk_text = ' '.join(current_chunk)
            chunk_meta = {
                'file_name': doc_metadata['title'],
                'page_number': page_num,
                'chunk_index': chunk_index,
                'total_pages': doc_metadata['total_pages'],
                'token_count': current_tokens
            }
            chunks.append((chunk_text, chunk_meta))
        
        return chunks


class DocxDocumentProcessor:
    """
    DOCX document processor (placeholder for future implementation).
    """
    
    def process(self, file_path: str) -> Tuple[Dict, List[Tuple[str, Dict]]]:
        """Process DOCX file"""
        raise NotImplementedError("DOCX processing not yet implemented")


class TextDocumentProcessor:
    """
    Plain text document processor (placeholder for future implementation).
    """
    
    def process(self, file_path: str) -> Tuple[Dict, List[Tuple[str, Dict]]]:
        """Process TXT file"""
        raise NotImplementedError("TXT processing not yet implemented")


def get_document_processor(file_path: str):
    """
    Factory function to get appropriate document processor.
    
    Args:
        file_path: Path to document file
    
    Returns:
        Document processor instance
    
    Raises:
        ValueError: If file type is not supported
    """
    ext = Path(file_path).suffix.lower()
    
    if ext == '.pdf':
        return PdfDocumentProcessor()
    elif ext == '.docx':
        return DocxDocumentProcessor()
    elif ext == '.txt':
        return TextDocumentProcessor()
    else:
        raise ValueError(f"Unsupported file type: {ext}")
