"""
DOCX document parser.
"""

import logging
from typing import List
from pathlib import Path

try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

from .models import ParsedPage

logger = logging.getLogger(__name__)


class DocxParser:
    """Parser for Microsoft Word DOCX files"""
    
    def __init__(self):
        """Initialize DOCX parser"""
        if not DOCX_AVAILABLE:
            raise RuntimeError("python-docx is required for DOCX parsing")
        logger.info("DOCX parser initialized")
    
    def parse(self, docx_path: str) -> List[ParsedPage]:
        """
        Parse DOCX file and extract content.
        
        Args:
            docx_path: Path to DOCX file
        
        Returns:
            List of ParsedPage (one page for entire document)
        """
        try:
            doc = Document(docx_path)
            
            # Extract text from all elements
            text_parts = []
            
            # Extract paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    # Preserve heading styles
                    if para.style.name.startswith('Heading'):
                        text_parts.append(f"\n## {para.text}\n")
                    else:
                        text_parts.append(para.text)
            
            # Extract tables
            for table in doc.tables:
                table_text = self._parse_table(table)
                if table_text:
                    text_parts.append(f"\n{table_text}\n")
            
            # Combine all text
            full_text = '\n'.join(text_parts)
            
            # Create single page for document
            parsed_page = ParsedPage(
                page_number=1,
                text=full_text,
                has_text_layer=True,
                total_chars=len(full_text),
                image_coverage=0.0,
                metadata={
                    'parser': 'docx',
                    'paragraphs': len(doc.paragraphs),
                    'tables': len(doc.tables),
                    'file_path': str(docx_path)
                }
            )
            
            logger.info(f"Parsed DOCX: {len(full_text)} chars, {len(doc.paragraphs)} paragraphs")
            return [parsed_page]
        
        except Exception as e:
            logger.error(f"Failed to parse DOCX {docx_path}: {e}")
            raise
    
    def _parse_table(self, table) -> str:
        """
        Parse table to markdown format.
        
        Args:
            table: python-docx Table object
        
        Returns:
            Markdown table string
        """
        try:
            rows = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows.append('| ' + ' | '.join(cells) + ' |')
            
            if not rows:
                return ""
            
            # Add header separator
            if len(rows) > 1:
                num_cols = len(table.rows[0].cells)
                separator = '| ' + ' | '.join(['---'] * num_cols) + ' |'
                rows.insert(1, separator)
            
            return '\n'.join(rows)
        
        except Exception as e:
            logger.warning(f"Failed to parse table: {e}")
            return ""
