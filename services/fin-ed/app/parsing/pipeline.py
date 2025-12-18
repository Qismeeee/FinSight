"""
Unified document parsing pipeline with page classification and OCR.
"""

import logging
import time
from pathlib import Path
from typing import List, Tuple, Dict, Optional

from .models import (
    DocumentParseResult,
    ParsedPage,
    PageClassification,
    PageClassifierConfig,
    ParsingConfig,
    DoclingConfig
)
from .classifier import PageClassifier
from .ocr import create_ocr_engine, OcrEngine
from .pdf_docling import DoclingPdfParser, DoclingConfig as DoclingParserConfig
from .docx_parser import DocxParser
from .txt_parser import TxtParser
from .csv_parser import CsvParser
from .xlsx_parser import XlsxParser
from .vietnamese_quality import load_vietnamese_dictionary

# Import existing chunking utilities
import sys
from app.core.retrieval.utils import (
    clean_vietnamese_text,
    split_vietnamese_sentences,
    normalize_whitespace,
    remove_headers_footers,
    is_valid_chunk,
    estimate_tokens
)

logger = logging.getLogger(__name__)


class DocumentParser:
    """
    Unified document parser supporting multiple formats with intelligent
    page classification and OCR.
    
    Supports: PDF, DOCX, TXT, CSV, XLSX
    """
    
    def __init__(
        self,
        config: PageClassifierConfig = None,
        parsing_config: ParsingConfig = None,
        ocr_enabled: bool = True,
        vietnamese_dict_path: str = None,
        chunk_size: int = 400,
        min_chunk_size: int = 150,
        max_chunk_size: int = 512,
        chunk_overlap: int = 60
    ):
        """
        Initialize document parser.
        
        Args:
            config: Page classification config
            parsing_config: Parsing pipeline configuration
            ocr_enabled: Enable OCR for scanned pages
            vietnamese_dict_path: Path to Vietnamese dictionary file
            chunk_size: Target chunk size in tokens
            min_chunk_size: Minimum chunk size
            max_chunk_size: Maximum chunk size
            chunk_overlap: Overlap between chunks
        """
        self.config = config or PageClassifierConfig()
        self.parsing_config = parsing_config or ParsingConfig()
        self.ocr_enabled = ocr_enabled and self.parsing_config.ocr_engine_type != 'none'
        
        # Initialize components
        self.classifier = PageClassifier(self.config)
        self.vietnamese_dict = load_vietnamese_dictionary(vietnamese_dict_path)
        
        # Initialize OCR engine via factory
        self.ocr_engine: Optional[OcrEngine] = None
        if self.ocr_enabled:
            try:
                ocr_kwargs = {}
                if self.parsing_config.ocr_engine_type == 'tesseract':
                    ocr_kwargs = {
                        'tesseract_cmd': self.parsing_config.tesseract_cmd,
                        'default_language': self.parsing_config.tesseract_lang,
                    }
                elif self.parsing_config.ocr_engine_type == 'paddle':
                    ocr_kwargs = {
                        'lang': self.parsing_config.paddle_lang,
                        'use_gpu': self.parsing_config.paddle_use_gpu,
                    }
                
                self.ocr_engine = create_ocr_engine(
                    engine_type=self.parsing_config.ocr_engine_type,
                    **ocr_kwargs
                )
                logger.info(f"OCR engine initialized: {self.parsing_config.ocr_engine_type}")
            except Exception as e:
                logger.warning(f"OCR initialization failed: {e}. OCR disabled.")
                self.ocr_enabled = False
        
        # Initialize PDF parser with backend preference and Docling config
        docling_cfg = None
        if self.parsing_config.docling_config:
            docling_cfg = DoclingParserConfig(
                artifacts_path=self.parsing_config.docling_config.artifacts_path,
                do_ocr=self.parsing_config.docling_config.do_ocr,
                do_table_structure=self.parsing_config.docling_config.do_table_structure,
                table_mode=self.parsing_config.docling_config.table_mode,
                generate_images=self.parsing_config.docling_config.generate_images,
                images_scale=self.parsing_config.docling_config.images_scale,
            )
        
        self.pdf_parser = DoclingPdfParser(
            preferred_backend=self.parsing_config.pdf_backend,
            config=docling_cfg
        )
        
        # Chunking parameters
        self.chunk_size = chunk_size
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        self.chunk_overlap = chunk_overlap
        
        logger.info(f"DocumentParser initialized (PDF backend: {self.parsing_config.pdf_backend}, OCR: {self.parsing_config.ocr_engine_type})")
    
    def parse_document(self, file_path: str) -> DocumentParseResult:
        """
        Parse document with format detection and intelligent processing.
        
        Args:
            file_path: Path to document file
        
        Returns:
            DocumentParseResult with parsed pages and metadata
        """
        start_time = time.time()
        
        # Detect file type
        file_type = self._detect_file_type(file_path)
        logger.info(f"Parsing {file_type.upper()} file: {file_path}")
        
        # Parse based on file type
        if file_type == 'pdf':
            pages = self._parse_pdf(file_path)
        elif file_type == 'docx':
            parser = DocxParser()
            pages = parser.parse(file_path)
        elif file_type == 'txt':
            parser = TxtParser()
            pages = parser.parse(file_path)
        elif file_type == 'csv':
            parser = CsvParser()
            pages = parser.parse(file_path)
        elif file_type == 'xlsx':
            parser = XlsxParser()
            pages = parser.parse(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        
        processing_time = time.time() - start_time
        
        # Create result
        result = DocumentParseResult(
            file_path=file_path,
            file_type=file_type,
            total_pages=len(pages),
            pages=pages,
            processing_time=processing_time
        )
        
        logger.info(
            f"✅ Parsed {file_path}: {len(pages)} pages in {processing_time:.2f}s"
        )
        
        return result
    
    def parse_and_chunk(
        self,
        file_path: str
    ) -> Tuple[Dict, List[Tuple[str, Dict]]]:
        """
        Parse document and create chunks (compatible with existing ingestion).
        
        Args:
            file_path: Path to document file
        
        Returns:
            Tuple of (doc_metadata, chunks_with_metadata)
        """
        # Parse document
        result = self.parse_document(file_path)
        
        # Create document metadata
        doc_metadata = {
            'title': Path(file_path).stem,
            'file_path': file_path,
            'file_type': result.file_type,
            'total_pages': result.total_pages,
            'processing_time': result.processing_time,
            'classification_summary': {
                k.value: v for k, v in result.classification_summary.items()
            },
            'ocr_pages': result.ocr_pages_count
        }
        
        # Chunk the full text
        chunks_with_metadata = self._create_chunks(result.pages, doc_metadata)
        
        logger.info(
            f"Created {len(chunks_with_metadata)} chunks from {result.total_pages} pages"
        )
        
        return doc_metadata, chunks_with_metadata
    
    def _detect_file_type(self, file_path: str) -> str:
        """Detect file type from extension"""
        ext = Path(file_path).suffix.lower()
        
        type_map = {
            '.pdf': 'pdf',
            '.docx': 'docx',
            '.doc': 'docx',
            '.txt': 'txt',
            '.csv': 'csv',
            '.xlsx': 'xlsx',
            '.xls': 'xlsx'
        }
        
        file_type = type_map.get(ext)
        if not file_type:
            raise ValueError(f"Unsupported file extension: {ext}")
        
        return file_type
    
    def _parse_pdf(self, pdf_path: str) -> List[ParsedPage]:
        """
        Parse PDF with page classification and OCR.
        
        Args:
            pdf_path: Path to PDF file
        
        Returns:
            List of ParsedPage objects
        """
        # Parse PDF pages
        pages = self.pdf_parser.parse_pdf(pdf_path)
        
        # Classify each page and apply OCR if needed
        for page in pages:
            classification = self.classifier.classify(page, self.vietnamese_dict)
            
            # Apply OCR based on classification and config
            if self.ocr_enabled and self._should_apply_ocr(classification, page):
                self._apply_ocr_to_page(pdf_path, page)
        
        return pages
    
    def _should_apply_ocr(self, classification: PageClassification, page: ParsedPage) -> bool:
        """
        Determine if OCR should be applied based on config and classification.
        
        Args:
            classification: Page classification result
            page: The parsed page
            
        Returns:
            True if OCR should be applied
        """
        # Use ParsingConfig's method for primary check
        if self.parsing_config.should_apply_ocr(classification):
            return True
        
        # For ambiguous pages, also check text quality
        if classification == PageClassification.AMBIGUOUS:
            if self.parsing_config.apply_ocr_for_ambiguous:
                if page.metrics and page.metrics.quality_score <= self.config.quality_score_bad:
                    return True
        
        return False
    
    def _apply_ocr_to_page(self, pdf_path: str, page: ParsedPage):
        """
        Apply OCR to a page.
        
        Args:
            pdf_path: Path to PDF file
            page: ParsedPage to apply OCR to
        """
        if not self.ocr_engine:
            logger.warning("OCR engine not available")
            return
        
        try:
            import fitz  # PyMuPDF
            
            # Open PDF and get page
            doc = fitz.open(pdf_path)
            ocr_result = self.ocr_engine.extract_text_from_pdf_page(
                doc,
                page.page_number - 1,  # 0-indexed
                language='vie',
                timeout=30
            )
            doc.close()
            
            if ocr_result.success and ocr_result.text:
                page.ocr_text = ocr_result.text
                page.ocr_confidence = ocr_result.confidence
                page.ocr_applied = True
                
                logger.info(
                    f"OCR applied to page {page.page_number}: "
                    f"{len(ocr_result.text)} chars, confidence={ocr_result.confidence:.1f}%"
                )
            else:
                logger.warning(
                    f"OCR failed for page {page.page_number}: {ocr_result.error}"
                )
        
        except Exception as e:
            logger.error(f"OCR error for page {page.page_number}: {e}")
    
    def _create_chunks(
        self,
        pages: List[ParsedPage],
        doc_metadata: Dict
    ) -> List[Tuple[str, Dict]]:
        """
        Create semantic chunks from pages with Vietnamese sentence awareness.
        
        Args:
            pages: List of ParsedPage objects
            doc_metadata: Document metadata
        
        Returns:
            List of (chunk_text, chunk_metadata) tuples
        """
        chunks = []
        
        # Combine all page text
        full_text = "\n\n".join(page.final_text for page in pages if page.final_text)
        
        # Clean text
        cleaned_text = clean_vietnamese_text(full_text)
        # Note: skip remove_headers_footers as it requires page-by-page processing
        
        # Split into sentences
        sentences = split_vietnamese_sentences(cleaned_text)
        
        # Create chunks
        current_chunk = []
        current_tokens = 0
        chunk_idx = 0
        
        for sentence in sentences:
            sentence = normalize_whitespace(sentence)
            if not sentence:
                continue
            
            sentence_tokens = estimate_tokens(sentence)
            
            # If adding this sentence exceeds max, save current chunk
            if current_tokens + sentence_tokens > self.max_chunk_size and current_chunk:
                chunk_text = ' '.join(current_chunk)
                
                if is_valid_chunk(chunk_text, self.min_chunk_size):
                    chunks.append(self._create_chunk_metadata(
                        chunk_text,
                        chunk_idx,
                        doc_metadata
                    ))
                    chunk_idx += 1
                
                # Start new chunk with overlap
                overlap_sentences = self._get_overlap_sentences(
                    current_chunk,
                    self.chunk_overlap
                )
                current_chunk = overlap_sentences + [sentence]
                current_tokens = sum(estimate_tokens(s) for s in current_chunk)
            else:
                current_chunk.append(sentence)
                current_tokens += sentence_tokens
                
                # Save if we reached target size
                if current_tokens >= self.chunk_size:
                    chunk_text = ' '.join(current_chunk)
                    
                    if is_valid_chunk(chunk_text, self.min_chunk_size):
                        chunks.append(self._create_chunk_metadata(
                            chunk_text,
                            chunk_idx,
                            doc_metadata
                        ))
                        chunk_idx += 1
                    
                    # Start new chunk with overlap
                    overlap_sentences = self._get_overlap_sentences(
                        current_chunk,
                        self.chunk_overlap
                    )
                    current_chunk = overlap_sentences
                    current_tokens = sum(estimate_tokens(s) for s in current_chunk)
        
        # Add final chunk
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            if is_valid_chunk(chunk_text, self.min_chunk_size):
                chunks.append(self._create_chunk_metadata(
                    chunk_text,
                    chunk_idx,
                    doc_metadata
                ))
        
        return chunks
    
    def _create_chunk_metadata(
        self,
        chunk_text: str,
        chunk_idx: int,
        doc_metadata: Dict
    ) -> Tuple[str, Dict]:
        """Create chunk with metadata"""
        metadata = {
            'chunk_index': chunk_idx,
            'file_type': doc_metadata.get('file_type'),
            'total_pages': doc_metadata.get('total_pages'),
            'token_count': estimate_tokens(chunk_text),
            'char_count': len(chunk_text)
        }
        
        # Add classification info if available
        if 'classification_summary' in doc_metadata:
            metadata['classification_summary'] = doc_metadata['classification_summary']
        
        if 'ocr_pages' in doc_metadata:
            metadata['ocr_pages'] = doc_metadata['ocr_pages']
        
        return (chunk_text, metadata)
    
    def _get_overlap_sentences(
        self,
        sentences: List[str],
        overlap_tokens: int
    ) -> List[str]:
        """Get sentences for overlap"""
        if not sentences:
            return []
        
        overlap_sentences = []
        tokens = 0
        
        # Take sentences from end until we have enough tokens
        for sentence in reversed(sentences):
            sentence_tokens = estimate_tokens(sentence)
            if tokens + sentence_tokens > overlap_tokens:
                break
            overlap_sentences.insert(0, sentence)
            tokens += sentence_tokens
        
        return overlap_sentences
