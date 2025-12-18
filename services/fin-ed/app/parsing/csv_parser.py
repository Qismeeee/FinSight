"""
CSV file parser.
"""

import logging
from typing import List
import io

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    import csv

from .models import ParsedPage

logger = logging.getLogger(__name__)


class CsvParser:
    """Parser for CSV files"""
    
    def __init__(self, max_rows: int = 10000):
        """
        Initialize CSV parser.
        
        Args:
            max_rows: Maximum rows to read (prevent memory issues)
        """
        self.max_rows = max_rows
        logger.info("CSV parser initialized")
    
    def parse(self, csv_path: str) -> List[ParsedPage]:
        """
        Parse CSV file to text representation.
        
        Args:
            csv_path: Path to CSV file
        
        Returns:
            List of ParsedPage (one page for entire CSV)
        """
        if PANDAS_AVAILABLE:
            return self._parse_with_pandas(csv_path)
        else:
            return self._parse_with_csv(csv_path)
    
    def _parse_with_pandas(self, csv_path: str) -> List[ParsedPage]:
        """Parse CSV using pandas"""
        try:
            # Read CSV
            df = pd.read_csv(csv_path, nrows=self.max_rows)
            
            # Convert to markdown table
            text = self._dataframe_to_markdown(df)
            
            # Create page
            parsed_page = ParsedPage(
                page_number=1,
                text=text,
                has_text_layer=True,
                total_chars=len(text),
                image_coverage=0.0,
                metadata={
                    'parser': 'csv_pandas',
                    'rows': len(df),
                    'columns': len(df.columns),
                    'column_names': list(df.columns),
                    'file_path': str(csv_path)
                }
            )
            
            logger.info(f"Parsed CSV: {len(df)} rows, {len(df.columns)} columns")
            return [parsed_page]
        
        except Exception as e:
            logger.error(f"Failed to parse CSV with pandas {csv_path}: {e}")
            raise
    
    def _parse_with_csv(self, csv_path: str) -> List[ParsedPage]:
        """Parse CSV using built-in csv module"""
        try:
            rows = []
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                for i, row in enumerate(reader):
                    if i >= self.max_rows:
                        break
                    rows.append(row)
            
            if not rows:
                raise ValueError("Empty CSV file")
            
            # Convert to markdown
            text = self._rows_to_markdown(rows)
            
            parsed_page = ParsedPage(
                page_number=1,
                text=text,
                has_text_layer=True,
                total_chars=len(text),
                image_coverage=0.0,
                metadata={
                    'parser': 'csv_builtin',
                    'rows': len(rows),
                    'columns': len(rows[0]) if rows else 0,
                    'file_path': str(csv_path)
                }
            )
            
            logger.info(f"Parsed CSV: {len(rows)} rows")
            return [parsed_page]
        
        except Exception as e:
            logger.error(f"Failed to parse CSV {csv_path}: {e}")
            raise
    
    def _dataframe_to_markdown(self, df: 'pd.DataFrame') -> str:
        """
        Convert pandas DataFrame to markdown table.
        
        Args:
            df: DataFrame
        
        Returns:
            Markdown table string
        """
        # Use pandas to_markdown if available
        try:
            return df.to_markdown(index=False)
        except AttributeError:
            pass
        
        # Fallback: manual markdown
        lines = []
        
        # Header
        headers = [str(col) for col in df.columns]
        lines.append('| ' + ' | '.join(headers) + ' |')
        lines.append('| ' + ' | '.join(['---'] * len(headers)) + ' |')
        
        # Rows
        for _, row in df.iterrows():
            cells = [str(val) for val in row]
            lines.append('| ' + ' | '.join(cells) + ' |')
        
        return '\n'.join(lines)
    
    def _rows_to_markdown(self, rows: List[List[str]]) -> str:
        """
        Convert list of rows to markdown table.
        
        Args:
            rows: List of rows (each row is list of cells)
        
        Returns:
            Markdown table string
        """
        if not rows:
            return ""
        
        lines = []
        
        # Header (first row)
        lines.append('| ' + ' | '.join(rows[0]) + ' |')
        lines.append('| ' + ' | '.join(['---'] * len(rows[0])) + ' |')
        
        # Data rows
        for row in rows[1:]:
            # Pad row if needed
            while len(row) < len(rows[0]):
                row.append('')
            lines.append('| ' + ' | '.join(row[:len(rows[0])]) + ' |')
        
        return '\n'.join(lines)
