"""
Excel XLSX file parser.
"""

import logging
from typing import List

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

from .models import ParsedPage

logger = logging.getLogger(__name__)


class XlsxParser:
    """Parser for Excel XLSX files"""
    
    def __init__(self, max_rows: int = 10000):
        """
        Initialize XLSX parser.
        
        Args:
            max_rows: Maximum rows per sheet to read
        """
        if not OPENPYXL_AVAILABLE:
            raise RuntimeError("openpyxl is required for XLSX parsing")
        
        self.max_rows = max_rows
        logger.info("XLSX parser initialized")
    
    def parse(self, xlsx_path: str) -> List[ParsedPage]:
        """
        Parse Excel file and extract all sheets.
        
        Args:
            xlsx_path: Path to XLSX file
        
        Returns:
            List of ParsedPage (one page per sheet)
        """
        try:
            # Load workbook
            wb = openpyxl.load_workbook(xlsx_path, data_only=True)
            
            pages = []
            
            # Process each sheet
            for sheet_idx, sheet_name in enumerate(wb.sheetnames):
                sheet = wb[sheet_name]
                
                # Extract sheet data
                sheet_text = self._parse_sheet(sheet)
                
                # Create page for sheet
                parsed_page = ParsedPage(
                    page_number=sheet_idx + 1,
                    text=sheet_text,
                    has_text_layer=True,
                    total_chars=len(sheet_text),
                    image_coverage=0.0,
                    metadata={
                        'parser': 'xlsx',
                        'sheet_name': sheet_name,
                        'sheet_index': sheet_idx,
                        'file_path': str(xlsx_path)
                    }
                )
                
                pages.append(parsed_page)
            
            wb.close()
            
            logger.info(f"Parsed XLSX: {len(pages)} sheets from {xlsx_path}")
            return pages
        
        except Exception as e:
            logger.error(f"Failed to parse XLSX {xlsx_path}: {e}")
            raise
    
    def _parse_sheet(self, sheet) -> str:
        """
        Parse worksheet to markdown table.
        
        Args:
            sheet: openpyxl Worksheet object
        
        Returns:
            Markdown table string
        """
        try:
            # Add sheet title
            lines = [f"# {sheet.title}\n"]
            
            # Get all rows (with max limit)
            rows = []
            for idx, row in enumerate(sheet.iter_rows(values_only=True)):
                if idx >= self.max_rows:
                    lines.append(f"\n*[Truncated at {self.max_rows} rows]*\n")
                    break
                
                # Skip completely empty rows
                if all(cell is None or str(cell).strip() == '' for cell in row):
                    continue
                
                # Convert cells to strings
                row_data = [self._format_cell(cell) for cell in row]
                rows.append(row_data)
            
            if not rows:
                return f"# {sheet.title}\n\n*[Empty sheet]*"
            
            # Find max columns
            max_cols = max(len(row) for row in rows)
            
            # Pad rows
            for row in rows:
                while len(row) < max_cols:
                    row.append('')
            
            # Create markdown table
            # Header (first row)
            if rows:
                lines.append('| ' + ' | '.join(rows[0]) + ' |')
                lines.append('| ' + ' | '.join(['---'] * max_cols) + ' |')
                
                # Data rows
                for row in rows[1:]:
                    lines.append('| ' + ' | '.join(row) + ' |')
            
            return '\n'.join(lines)
        
        except Exception as e:
            logger.error(f"Failed to parse sheet {sheet.title}: {e}")
            return f"# {sheet.title}\n\n*[Error parsing sheet: {e}]*"
    
    def _format_cell(self, cell_value) -> str:
        """
        Format cell value to string.
        
        Args:
            cell_value: Cell value (any type)
        
        Returns:
            Formatted string
        """
        if cell_value is None:
            return ''
        
        # Handle formulas (data_only=True should give results)
        if isinstance(cell_value, (int, float)):
            # Format numbers nicely
            if isinstance(cell_value, float):
                # Check if it's actually an integer
                if cell_value.is_integer():
                    return str(int(cell_value))
                return f"{cell_value:.2f}"
            return str(cell_value)
        
        # Convert to string and clean
        value = str(cell_value).strip()
        
        # Escape pipe characters in markdown
        value = value.replace('|', '\\|')
        
        return value
