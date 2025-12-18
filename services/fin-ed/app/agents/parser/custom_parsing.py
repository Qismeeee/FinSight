from typing import List, Dict, Any, Optional
import logging
from pathlib import Path

try:
    from llama_index.readers.file import PyMuPDFReader
except ImportError:
    try:
        from llama_index.readers.file import PDFReader as PyMuPDFReader
    except ImportError:
        PyMuPDFReader = None

logger = logging.getLogger(__name__)

class FallbackPDFReader:
    """Simple PDF reader using LlamaIndex built-in capabilities"""
    
    def __init__(self):
        self.primary_reader = None
        self._init_reader()
    
    def _init_reader(self):
        """Initialize the best available PDF reader"""
        try:
            if PyMuPDFReader:
                self.primary_reader = PyMuPDFReader()
                logger.info("✅ Using PyMuPDF reader")
            else:
                # Fallback to basic pypdf (already installed)
                from llama_index.readers.file import PDFReader
                self.primary_reader = PDFReader()
                logger.info("✅ Using PyPDF reader")
        except Exception as e:
            logger.warning(f"PDF reader init failed: {e}")
            self.primary_reader = None
    
    def load_data(self, file_path: Path, extra_info: Optional[Dict] = None) -> List[Any]:
        """Load PDF documents"""
        if not self.primary_reader:
            raise RuntimeError("No PDF reader available")
        
        try:
            # Convert Path to string if needed
            file_str = str(file_path)
            documents = self.primary_reader.load_data(file_str, extra_info=extra_info)
            logger.info(f"✅ Parsed PDF: {file_path.name} ({len(documents)} pages)")
            return documents
            
        except Exception as e:
            logger.error(f"❌ PDF parsing failed for {file_path}: {e}")
            # Return empty list instead of crashing
            return []