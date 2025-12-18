"""
Document parsing module with page classification and multi-format support.

Features:
- Multi-format support: PDF, DOCX, TXT, CSV, XLSX
- Intelligent page classification (native vs scanned)
- Vietnamese OCR with Tesseract or PaddleOCR
- Configurable PDF backends (Docling, PyMuPDF)
- Semantic chunking with Vietnamese sentence awareness
"""

from .models import (
    PageClassification,
    PageMetrics,
    PageClassifierConfig,
    DoclingConfig,
    ParsingConfig,
    ParsedPage,
    OcrResult,
    DocumentParseResult
)
from .classifier import PageClassifier
from .ocr import OcrEngine, TesseractOcrEngine, PaddleOcrEngine, create_ocr_engine
from .pipeline import DocumentParser
from .pdf_docling import DoclingPdfParser, get_pdf_parser

__all__ = [
    # Models
    'PageClassification',
    'PageMetrics',
    'PageClassifierConfig',
    'DoclingConfig',
    'ParsingConfig',
    'ParsedPage',
    'OcrResult',
    'DocumentParseResult',
    # Classifiers
    'PageClassifier',
    # OCR
    'OcrEngine',
    'TesseractOcrEngine',
    'PaddleOcrEngine',
    'create_ocr_engine',
    # Parsers
    'DocumentParser',
    'DoclingPdfParser',
    'get_pdf_parser',
]
