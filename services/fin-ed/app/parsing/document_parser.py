"""
Smart document parser with Vietnamese text quality detection and OCR fallback.

Handles 4 PDF types:
1. Native PDF - Has real text layer, use directly
2. Scanned with fake OCR - Has text but poor quality, re-OCR
3. Scanned with garbage text - Has text but unreadable, re-OCR  
4. Pure scanned - No text layer, OCR required
"""

import logging
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from enum import Enum

import fitz  # PyMuPDF

from .vietnamese_quality import (
    eval_text_layer_quality,
    load_vietnamese_dictionary,
    PageMetrics
)
from .models import PageClassifierConfig

logger = logging.getLogger(__name__)


class PdfType(Enum):
    """PDF classification based on text layer quality."""
    NATIVE = 1          # Good text layer, use directly
    FAKE_OCR = 2        # Has text but poor quality (wrong accents)
    GARBAGE_TEXT = 3    # Has text but unreadable garbage
    PURE_SCANNED = 4    # No text layer, images only


@dataclass
class PageAnalysis:
    """Analysis result for a single page."""
    page_num: int
    raw_text: str
    has_images: bool
    metrics: Optional[PageMetrics]
    needs_ocr: bool
    quality_score: float
    final_text: str = ""


class SmartDocumentParser:
    """
    Document parser with intelligent text quality detection.
    
    Flow:
    1. Extract text with PyMuPDF
    2. Evaluate Vietnamese text quality
    3. If quality < threshold → OCR with PaddleOCR/Tesseract
    4. Chunk and return
    """
    
    def __init__(
        self,
        quality_threshold: float = 60.0,
        ocr_engine: str = "tesseract",  # "tesseract" or "paddle"
        chunk_size: int = 400,
        min_chunk_size: int = 100,
        max_chunk_size: int = 512,
        chunk_overlap: int = 50
    ):
        self.quality_threshold = quality_threshold
        self.ocr_engine_type = ocr_engine
        self.chunk_size = chunk_size
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        self.chunk_overlap = chunk_overlap
        
        self.config = PageClassifierConfig()
        self.vietnamese_dict = load_vietnamese_dictionary()
        self.ocr_engine = None
        self._ocr_initialized = False
    
    def _init_ocr(self):
        """Lazy initialize OCR engine using factory pattern from ocr.py."""
        if self._ocr_initialized:
            return

        from .ocr import create_ocr_engine

        # Try requested engine type (paddle or tesseract)
        try:
            self.ocr_engine = create_ocr_engine(
                engine_type=self.ocr_engine_type,
                default_language='vie'
            )
            if self.ocr_engine:
                logger.info(f"OCR engine initialized: {self.ocr_engine_type}")
            else:
                logger.warning("No OCR engine available")
        except RuntimeError as e:
            # If paddle fails, fallback to tesseract
            if self.ocr_engine_type == "paddle":
                logger.warning(f"PaddleOCR not available: {e}")
                logger.info("Falling back to Tesseract...")
                try:
                    self.ocr_engine = create_ocr_engine(
                        engine_type='tesseract',
                        default_language='vie'
                    )
                    self.ocr_engine_type = "tesseract"
                    logger.info("OCR engine initialized: tesseract (fallback)")
                except RuntimeError as e2:
                    logger.error(f"Tesseract initialization failed: {e2}")
                    self.ocr_engine = None
            else:
                logger.error(f"OCR initialization failed: {e}")
                self.ocr_engine = None
        except Exception as e:
            logger.error(f"Unexpected OCR initialization error: {e}")
            self.ocr_engine = None

        self._ocr_initialized = True
    
    def _analyze_page(self, page: fitz.Page, page_num: int) -> PageAnalysis:
        """Analyze a single page for text quality."""
        raw_text = page.get_text().strip()
        images = page.get_images()
        has_images = len(images) > 0
        
        if not raw_text:
            return PageAnalysis(
                page_num=page_num,
                raw_text="",
                has_images=has_images,
                metrics=None,
                needs_ocr=has_images,
                quality_score=0.0
            )
        
        metrics, is_good = eval_text_layer_quality(
            raw_text,
            config=self.config,
            dictionary=self.vietnamese_dict
        )
        
        needs_ocr = not is_good and has_images
        
        return PageAnalysis(
            page_num=page_num,
            raw_text=raw_text,
            has_images=has_images,
            metrics=metrics,
            needs_ocr=needs_ocr,
            quality_score=metrics.quality_score if metrics else 0.0
        )
    
    def _classify_pdf(self, analyses: List[PageAnalysis]) -> PdfType:
        """Classify PDF type based on page analyses."""
        if not analyses:
            return PdfType.NATIVE
        
        total = len(analyses)
        no_text_count = sum(1 for a in analyses if not a.raw_text and a.has_images)
        good_quality_count = sum(1 for a in analyses if a.quality_score >= self.quality_threshold)
        garbage_count = sum(1 for a in analyses if a.metrics and a.metrics.is_bad)
        
        no_text_ratio = no_text_count / total
        good_ratio = good_quality_count / total
        garbage_ratio = garbage_count / total
        
        if no_text_ratio >= 0.8:
            return PdfType.PURE_SCANNED
        elif good_ratio >= 0.7:
            return PdfType.NATIVE
        elif garbage_ratio >= 0.5:
            return PdfType.GARBAGE_TEXT
        else:
            return PdfType.FAKE_OCR
    
    def _ocr_page(self, pdf_path: str, page_num: int) -> str:
        """OCR a single page using OcrEngine abstraction."""
        if not self.ocr_engine:
            return ""

        try:
            doc = fitz.open(pdf_path)
            try:
                # Validate page number
                if page_num < 0 or page_num >= len(doc):
                    logger.error(f"Invalid page number: {page_num} (doc has {len(doc)} pages)")
                    return ""

                # Use OcrEngine.extract_text_from_pdf_page() method
                result = self.ocr_engine.extract_text_from_pdf_page(
                    pdf_doc=doc,
                    page_num=page_num,
                    language='vie'
                )

                if result.success and result.text:
                    logger.debug(
                        f"Page {page_num}: OCR'd {len(result.text)} chars "
                        f"(confidence: {result.confidence:.1f}%)"
                    )
                    return result.text
                else:
                    if result.error:
                        logger.warning(f"OCR failed for page {page_num}: {result.error}")
                    return ""

            finally:
                doc.close()

        except Exception as e:
            logger.error(f"OCR failed for page {page_num}: {e}")
            return ""
    
    def _chunk_text(self, text: str, title: str = "") -> List[Tuple[str, Dict]]:
        """Split text into chunks with metadata."""
        if not text:
            return []
        
        paragraphs = text.split('\n\n')
        chunks = []
        current_chunk = ""
        chunk_idx = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            if len(current_chunk) + len(para) + 2 <= self.max_chunk_size * 4:
                current_chunk += ("\n\n" if current_chunk else "") + para
            else:
                if current_chunk and len(current_chunk) >= self.min_chunk_size * 2:
                    chunks.append((current_chunk, {
                        "chunk_index": chunk_idx,
                        "title": title
                    }))
                    chunk_idx += 1
                current_chunk = para
        
        if current_chunk and len(current_chunk) >= self.min_chunk_size:
            chunks.append((current_chunk, {
                "chunk_index": chunk_idx,
                "title": title
            }))
        
        return chunks
    
    def parse_and_chunk(self, file_path: str) -> Tuple[Dict[str, Any], List[Tuple[str, Dict]]]:
        """
        Parse document and return chunks.
        
        Returns:
            Tuple of (doc_metadata, list of (chunk_text, chunk_metadata))
        """
        path = Path(file_path)
        file_ext = path.suffix.lower()
        
        if file_ext == '.pdf':
            return self._parse_pdf(file_path)
        elif file_ext == '.txt':
            return self._parse_txt(file_path)
        elif file_ext == '.docx':
            return self._parse_docx(file_path)
        else:
            logger.warning(f"Unsupported file type: {file_ext}")
            return {}, []
    
    def _parse_pdf(self, file_path: str) -> Tuple[Dict[str, Any], List[Tuple[str, Dict]]]:
        """Parse PDF with quality detection and OCR fallback."""
        path = Path(file_path)
        
        try:
            doc = fitz.open(file_path)
            total_pages = len(doc)
            
            analyses: List[PageAnalysis] = []
            for i in range(total_pages):
                analysis = self._analyze_page(doc[i], i)
                analyses.append(analysis)
            
            doc.close()
            
            pdf_type = self._classify_pdf(analyses)
            logger.info(f"📄 PDF classified as: {pdf_type.name} ({total_pages} pages)")
            
            ocr_needed = [a for a in analyses if a.needs_ocr]

            if ocr_needed and pdf_type != PdfType.NATIVE:
                self._init_ocr()

                if self.ocr_engine:
                    logger.info(f"OCR required for {len(ocr_needed)} pages")
                    for analysis in ocr_needed:
                        ocr_text = self._ocr_page(file_path, analysis.page_num)
                        if ocr_text:
                            analysis.final_text = ocr_text
                            logger.debug(f"Page {analysis.page_num}: OCR'd {len(ocr_text)} chars")
                        else:
                            analysis.final_text = analysis.raw_text
                else:
                    # OCR unavailable for scanned/garbage PDFs - return error metadata
                    logger.error(f"OCR unavailable for {pdf_type.name} PDF - cannot extract text")
                    return {
                        "title": path.stem,
                        "file_type": "pdf",
                        "error": f"OCR unavailable for {pdf_type.name} PDF. Tesseract installation may be missing.",
                        "pdf_type": pdf_type.value,
                        "pdf_type_name": pdf_type.name,
                        "total_pages": total_pages
                    }, []
            
            for analysis in analyses:
                if not analysis.final_text:
                    analysis.final_text = analysis.raw_text
            
            full_text = "\n\n".join(a.final_text for a in analyses if a.final_text)
            
            avg_quality = sum(a.quality_score for a in analyses) / len(analyses) if analyses else 0
            ocr_pages = sum(1 for a in analyses if a.needs_ocr and a.final_text != a.raw_text)
            
            doc_metadata = {
                "title": path.stem,
                "file_type": "pdf",
                "total_pages": total_pages,
                "pdf_type": pdf_type.value,
                "pdf_type_name": pdf_type.name,
                "avg_quality_score": round(avg_quality, 2),
                "ocr_pages": ocr_pages,
                "ocr_engine": self.ocr_engine_type if ocr_pages > 0 else None
            }
            
            chunks = self._chunk_text(full_text, path.stem)
            
            return doc_metadata, chunks
            
        except Exception as e:
            logger.error(f"PDF parsing failed: {e}", exc_info=True)
            return {}, []
    
    def _parse_txt(self, file_path: str) -> Tuple[Dict[str, Any], List[Tuple[str, Dict]]]:
        """Parse text file."""
        path = Path(file_path)
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            doc_metadata = {
                "title": path.stem,
                "file_type": "txt",
                "total_pages": 1
            }
            
            chunks = self._chunk_text(text, path.stem)
            return doc_metadata, chunks
            
        except Exception as e:
            logger.error(f"TXT parsing failed: {e}")
            return {}, []
    
    def _parse_docx(self, file_path: str) -> Tuple[Dict[str, Any], List[Tuple[str, Dict]]]:
        """Parse DOCX file."""
        path = Path(file_path)
        try:
            from docx import Document
            doc = Document(file_path)
            
            text = "\n\n".join(para.text for para in doc.paragraphs if para.text.strip())
            
            doc_metadata = {
                "title": path.stem,
                "file_type": "docx",
                "total_pages": 1
            }
            
            chunks = self._chunk_text(text, path.stem)
            return doc_metadata, chunks
            
        except Exception as e:
            logger.error(f"DOCX parsing failed: {e}")
            return {}, []


_parser: Optional[SmartDocumentParser] = None


def get_parser(
    ocr_enabled: bool = True,
    ocr_engine: str = "tesseract"
) -> SmartDocumentParser:
    """Get or create the global document parser instance."""
    global _parser
    if _parser is None:
        _parser = SmartDocumentParser(
            quality_threshold=60.0,
            ocr_engine=ocr_engine if ocr_enabled else "none"
        )
    return _parser


async def parse_document(file_path: str, enable_ocr: bool = True) -> Dict[str, Any]:
    """
    Parse a document and return structured chunks.
    
    Handles 4 PDF types:
    1. Native PDF - Good text, use directly
    2. Fake OCR - Poor quality text, re-OCR
    3. Garbage text - Unreadable, re-OCR
    4. Pure scanned - No text, OCR
    
    Args:
        file_path: Path to the document file
        enable_ocr: Enable OCR for scanned/poor quality PDFs
        
    Returns:
        Dict with title, file_type, chunks, pdf_type, etc.
    """
    try:
        path = Path(file_path)
        
        if not path.exists():
            logger.error(f"File not found: {file_path}")
            return None
        
        parser = get_parser(ocr_enabled=enable_ocr)
        
        loop = asyncio.get_event_loop()
        doc_metadata, chunks_with_metadata = await loop.run_in_executor(
            None,
            lambda: parser.parse_and_chunk(str(path))
        )
        
        if not doc_metadata:
            logger.warning(f"No parse result for {file_path}")
            return None
        
        chunks = []
        for text, metadata in chunks_with_metadata:
            chunks.append({
                "text": text,
                "page_number": metadata.get("page_number"),
                "chunk_index": metadata.get("chunk_index", 0)
            })
        
        file_size = path.stat().st_size if path.exists() else 0
        
        result = {
            "title": doc_metadata.get("title", path.name),
            "file_type": doc_metadata.get("file_type", "unknown"),
            "file_size": file_size,
            "total_pages": doc_metadata.get("total_pages", 1),
            "language": "vi",
            "source_type": doc_metadata.get("file_type", "pdf"),
            "chunks": chunks,
            "metadata": doc_metadata,
            "pdf_type": doc_metadata.get("pdf_type"),
            "pdf_type_name": doc_metadata.get("pdf_type_name"),
            "avg_quality_score": doc_metadata.get("avg_quality_score"),
            "ocr_pages": doc_metadata.get("ocr_pages", 0)
        }
        
        if not chunks:
            pdf_type = doc_metadata.get("pdf_type_name", "UNKNOWN")
            if pdf_type in ("PURE_SCANNED", "GARBAGE_TEXT", "FAKE_OCR"):
                result["error"] = (
                    f"PDF type: {pdf_type}. "
                    f"OCR was {'attempted but failed' if enable_ocr else 'disabled'}. "
                    f"Quality score: {doc_metadata.get('avg_quality_score', 0):.1f}%"
                )
        
        return result
        
    except Exception as e:
        logger.error(f"Error parsing document {file_path}: {e}", exc_info=True)
        return None
