"""
Advanced PDF parsing using Docling library with PyMuPDF fallback.
Supports local models, configurable backend, and structured output.
"""

import logging
import os
from typing import List, Optional, Literal
from pathlib import Path

try:
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        TableFormerMode,
    )
    DOCLING_AVAILABLE = True
except ImportError:
    DOCLING_AVAILABLE = False

import fitz  # PyMuPDF - always available as fallback

from .models import ParsedPage

logger = logging.getLogger(__name__)

# Default local models path
DEFAULT_MODELS_PATH = os.getenv(
    "DOCLING_ARTIFACTS_PATH",
    str(Path(__file__).parent.parent.parent.parent.parent / "models" / "docling-full")
)


class DoclingConfig:
    """Configuration for Docling PDF parser"""
    
    def __init__(
        self,
        artifacts_path: Optional[str] = None,
        do_ocr: bool = False,
        do_table_structure: bool = True,
        table_mode: str = "accurate",  # "accurate" | "fast"
        generate_images: bool = False,
        images_scale: float = 2.0,
    ):
        self.artifacts_path = artifacts_path or DEFAULT_MODELS_PATH
        self.do_ocr = do_ocr
        self.do_table_structure = do_table_structure
        self.table_mode = table_mode
        self.generate_images = generate_images
        self.images_scale = images_scale


class DoclingPdfParser:
    """
    Advanced PDF parser with configurable backend.
    
    Supports:
    - Docling: Better layout detection, table extraction, multi-column
    - PyMuPDF: Fast, reliable fallback for native PDFs
    - Local models: No network required after initial download
    """
    
    def __init__(
        self,
        preferred_backend: Literal["auto", "docling", "pymupdf"] = "auto",
        config: Optional[DoclingConfig] = None
    ):
        """
        Initialize PDF parser with backend preference.
        
        Args:
            preferred_backend: 
                - 'auto': Use Docling if available, else PyMuPDF
                - 'docling': Force Docling (fallback to PyMuPDF on error)
                - 'pymupdf': Always use PyMuPDF
            config: Docling configuration (models path, OCR, tables, etc.)
        """
        self.preferred_backend = preferred_backend
        self.config = config or DoclingConfig()
        self.converter = None
        self.use_docling = False
        
        # Determine actual backend to use
        if preferred_backend == "pymupdf":
            self.use_docling = False
            logger.info("PDF parser using PyMuPDF backend (configured)")
        elif preferred_backend == "docling":
            if DOCLING_AVAILABLE:
                self._init_docling()
            else:
                logger.warning(
                    "Docling requested but not available. "
                    "Install with: pip install docling"
                )
                self.use_docling = False
        else:  # auto
            if DOCLING_AVAILABLE:
                self._init_docling()
            else:
                self.use_docling = False
                logger.info("PDF parser using PyMuPDF backend (Docling not available)")
    
    def _init_docling(self):
        """Initialize Docling converter with local models"""
        try:
            # Check if models exist
            models_path = Path(self.config.artifacts_path)
            if not models_path.exists():
                logger.warning(
                    f"Docling models not found at {models_path}. "
                    "Run: docling-tools models download"
                )
                self.use_docling = False
                return
            
            # Configure pipeline options
            pipeline_options = PdfPipelineOptions(
                artifacts_path=str(models_path),
                do_ocr=self.config.do_ocr,
                do_table_structure=self.config.do_table_structure,
                generate_picture_images=self.config.generate_images,
                images_scale=self.config.images_scale,
            )
            
            # Set table mode
            if self.config.do_table_structure:
                if self.config.table_mode == "accurate":
                    pipeline_options.table_structure_options.mode = TableFormerMode.ACCURATE
                else:
                    pipeline_options.table_structure_options.mode = TableFormerMode.FAST
            
            # Create converter with options
            self.converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
                }
            )
            self.use_docling = True
            logger.info(
                f"PDF parser using Docling backend "
                f"(models: {models_path}, tables: {self.config.table_mode})"
            )
            
        except Exception as e:
            logger.warning(f"Failed to initialize Docling: {e}")
            self.use_docling = False
            self.converter = None
    
    def parse_pdf(self, pdf_path: str) -> List[ParsedPage]:
        """
        Parse PDF and extract pages with layout information.
        
        Args:
            pdf_path: Path to PDF file
        
        Returns:
            List of ParsedPage objects
        """
        if self.use_docling and self.converter:
            try:
                return self._parse_with_docling(pdf_path)
            except Exception as e:
                logger.error(f"Docling parsing failed: {e}, falling back to PyMuPDF")
                return self._parse_with_pymupdf(pdf_path)
        return self._parse_with_pymupdf(pdf_path)
    
    def _parse_with_docling(self, pdf_path: str) -> List[ParsedPage]:
        """
        Parse PDF using Docling for better structure extraction.
        
        Features:
        - Layout-aware text extraction (Heron model)
        - Table detection and formatting (TableFormer)
        - Multi-column support
        - Reading order preservation
        - Figure classification
        """
        result = self.converter.convert(pdf_path)
        pages = []
        
        # Get document for page-level info
        doc = result.document
        
        # Export full markdown for structured output
        full_markdown = doc.export_to_markdown()
        
        # Process each page
        page_count = len(doc.pages) if hasattr(doc, 'pages') else 1
        
        for page_num in range(page_count):
            page_data = doc.pages[page_num] if hasattr(doc, 'pages') else None
            
            # Extract page text
            if page_data:
                page_text = self._extract_docling_page_text(doc, page_num)
            else:
                # Single page or no page info - use full markdown
                page_text = full_markdown
            
            # Get page dimensions and metadata
            page_width = getattr(page_data, 'width', 0) if page_data else 0
            page_height = getattr(page_data, 'height', 0) if page_data else 0
            
            # Check for tables
            has_tables = self._page_has_tables(doc, page_num)
            
            # Estimate image coverage
            image_coverage = self._estimate_image_coverage(doc, page_num)
            
            has_text_layer = len(page_text.strip()) > 0
            total_chars = len(page_text)
            
            parsed_page = ParsedPage(
                page_number=page_num + 1,
                text=page_text,
                image_coverage=image_coverage,
                has_text_layer=has_text_layer,
                total_chars=total_chars,
                metadata={
                    'parser': 'docling',
                    'page_width': page_width,
                    'page_height': page_height,
                    'has_tables': has_tables,
                    'model': 'heron',
                }
            )
            pages.append(parsed_page)
        
        logger.info(f"Parsed {len(pages)} pages with Docling from {pdf_path}")
        return pages
    
    def _extract_docling_page_text(self, doc, page_num: int) -> str:
        """
        Extract text from specific page with structure preservation.
        """
        try:
            # Try to get page-specific content
            if hasattr(doc, 'pages') and page_num < len(doc.pages):
                page = doc.pages[page_num]
                
                # Try export_to_markdown on page level
                if hasattr(page, 'export_to_markdown'):
                    return page.export_to_markdown()
                
                # Collect text items from page
                text_parts = []
                for item in getattr(doc, 'texts', []):
                    if hasattr(item, 'prov') and item.prov:
                        for prov in item.prov:
                            if hasattr(prov, 'page_no') and prov.page_no == page_num + 1:
                                if hasattr(item, 'text') and item.text:
                                    text_parts.append(item.text)
                
                # Add tables
                for table in getattr(doc, 'tables', []):
                    if hasattr(table, 'prov') and table.prov:
                        for prov in table.prov:
                            if hasattr(prov, 'page_no') and prov.page_no == page_num + 1:
                                table_md = self._format_table(table)
                                if table_md:
                                    text_parts.append(table_md)
                
                if text_parts:
                    return '\n\n'.join(text_parts)
            
            # Fallback: return portion of full markdown
            full_md = doc.export_to_markdown()
            return full_md
            
        except Exception as e:
            logger.warning(f"Error extracting page {page_num} text: {e}")
            return ""
    
    def _format_table(self, table) -> Optional[str]:
        """Format a Docling table as markdown"""
        try:
            if hasattr(table, 'export_to_markdown'):
                return table.export_to_markdown()
            
            if hasattr(table, 'data') and table.data:
                rows = table.data.grid
                if not rows:
                    return None
                
                lines = []
                for i, row in enumerate(rows):
                    cells = [str(cell.text) if hasattr(cell, 'text') else str(cell) for cell in row]
                    line = "| " + " | ".join(cells) + " |"
                    lines.append(line)
                    if i == 0:
                        lines.append("|" + "|".join(["---"] * len(cells)) + "|")
                
                return "\n".join(lines)
        except Exception:
            pass
        return None
    
    def _page_has_tables(self, doc, page_num: int) -> bool:
        """Check if page contains tables"""
        try:
            for table in getattr(doc, 'tables', []):
                if hasattr(table, 'prov') and table.prov:
                    for prov in table.prov:
                        if hasattr(prov, 'page_no') and prov.page_no == page_num + 1:
                            return True
        except Exception:
            pass
        return False
    
    def _estimate_image_coverage(self, doc, page_num: int) -> float:
        """Estimate image coverage for page"""
        try:
            image_count = 0
            for pic in getattr(doc, 'pictures', []):
                if hasattr(pic, 'prov') and pic.prov:
                    for prov in pic.prov:
                        if hasattr(prov, 'page_no') and prov.page_no == page_num + 1:
                            image_count += 1
            
            # Rough estimate: each image ~20% coverage
            return min(image_count * 0.2, 0.9)
        except Exception:
            return 0.0
    
    def _parse_with_pymupdf(self, pdf_path: str) -> List[ParsedPage]:
        """
        Parse PDF using PyMuPDF (fitz).
        
        Fast and reliable for native PDFs.
        """
        try:
            doc = fitz.open(pdf_path)
            pages = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # Extract text with layout preservation
                text = page.get_text("text")
                
                # Get page dimensions
                page_rect = page.rect
                
                # Calculate image coverage
                image_coverage = self._calculate_image_coverage_pymupdf(page, page_rect)
                
                has_text_layer = len(text.strip()) > 20
                total_chars = len(text)
                
                parsed_page = ParsedPage(
                    page_number=page_num + 1,
                    text=text,
                    image_coverage=image_coverage,
                    has_text_layer=has_text_layer,
                    total_chars=total_chars,
                    metadata={
                        'parser': 'pymupdf',
                        'page_width': page_rect.width,
                        'page_height': page_rect.height,
                        'has_tables': False,
                    }
                )
                pages.append(parsed_page)
            
            doc.close()
            logger.info(f"Parsed {len(pages)} pages with PyMuPDF from {pdf_path}")
            return pages
        
        except Exception as e:
            logger.error(f"PyMuPDF parsing failed for {pdf_path}: {e}")
            raise
    
    def _calculate_image_coverage_pymupdf(self, page, page_rect) -> float:
        """Calculate fraction of page covered by images"""
        image_list = page.get_images()
        if not image_list:
            return 0.0
        
        page_area = page_rect.width * page_rect.height
        if page_area <= 0:
            return 0.0
        
        image_area = 0
        for img in image_list:
            try:
                xref = img[0]
                img_rects = page.get_image_rects(xref)
                for rect in img_rects:
                    image_area += rect.width * rect.height
            except Exception:
                pass
        
        return min(image_area / page_area, 1.0)


# Singleton parser instance (lazy initialization)
_default_parser: Optional[DoclingPdfParser] = None


def get_pdf_parser(
    backend: str = "auto",
    config: Optional[DoclingConfig] = None
) -> DoclingPdfParser:
    """
    Get or create PDF parser instance.
    
    Args:
        backend: 'auto', 'docling', or 'pymupdf'
        config: Optional DoclingConfig
    
    Returns:
        DoclingPdfParser instance
    """
    global _default_parser
    
    if _default_parser is None or config is not None:
        _default_parser = DoclingPdfParser(
            preferred_backend=backend,
            config=config
        )
    
    return _default_parser
