"""
Plain text file parser with encoding detection.
"""

import logging
from typing import List, Optional

try:
    import chardet
    CHARDET_AVAILABLE = True
except ImportError:
    CHARDET_AVAILABLE = False

from .models import ParsedPage

logger = logging.getLogger(__name__)


class TxtParser:
    """Parser for plain text files with encoding detection"""
    
    def __init__(self):
        """Initialize text parser"""
        logger.info("TXT parser initialized")
    
    def parse(self, txt_path: str, encoding: Optional[str] = None) -> List[ParsedPage]:
        """
        Parse text file with automatic encoding detection.
        
        Args:
            txt_path: Path to text file
            encoding: Explicit encoding (auto-detect if None)
        
        Returns:
            List of ParsedPage (one page for entire file)
        """
        try:
            # Detect encoding if not provided
            if encoding is None:
                encoding = self._detect_encoding(txt_path)
                logger.info(f"Detected encoding: {encoding}")
            
            # Read file with detected/specified encoding
            try:
                with open(txt_path, 'r', encoding=encoding) as f:
                    text = f.read()
            except UnicodeDecodeError:
                # Fallback encodings
                logger.warning(f"Failed to decode with {encoding}, trying fallbacks")
                for fallback in ['utf-8', 'latin-1', 'windows-1252', 'cp1252']:
                    try:
                        with open(txt_path, 'r', encoding=fallback) as f:
                            text = f.read()
                        encoding = fallback
                        logger.info(f"Successfully decoded with {fallback}")
                        break
                    except UnicodeDecodeError:
                        continue
                else:
                    raise ValueError(f"Failed to decode file with any encoding")
            
            # Create single page
            parsed_page = ParsedPage(
                page_number=1,
                text=text,
                has_text_layer=True,
                total_chars=len(text),
                image_coverage=0.0,
                metadata={
                    'parser': 'txt',
                    'encoding': encoding,
                    'file_path': str(txt_path)
                }
            )
            
            logger.info(f"Parsed TXT: {len(text)} chars, encoding={encoding}")
            return [parsed_page]
        
        except Exception as e:
            logger.error(f"Failed to parse TXT {txt_path}: {e}")
            raise
    
    def _detect_encoding(self, file_path: str) -> str:
        """
        Detect file encoding using chardet.
        
        Args:
            file_path: Path to file
        
        Returns:
            Detected encoding name
        """
        if not CHARDET_AVAILABLE:
            logger.warning("chardet not available, defaulting to utf-8")
            return 'utf-8'
        
        try:
            # Read sample of file
            with open(file_path, 'rb') as f:
                raw_data = f.read(100000)  # Read first 100KB
            
            # Detect encoding
            result = chardet.detect(raw_data)
            encoding = result.get('encoding', 'utf-8')
            confidence = result.get('confidence', 0)
            
            logger.debug(f"Encoding detection: {encoding} (confidence: {confidence:.2f})")
            
            # Use UTF-8 if confidence is too low
            if confidence < 0.7:
                logger.warning(f"Low confidence ({confidence:.2f}), defaulting to utf-8")
                return 'utf-8'
            
            return encoding or 'utf-8'
        
        except Exception as e:
            logger.error(f"Encoding detection failed: {e}")
            return 'utf-8'
