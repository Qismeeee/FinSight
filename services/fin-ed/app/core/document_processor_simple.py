import os
import hashlib
from typing import List, Dict, Any
from pathlib import Path
import logging
import re
from datetime import datetime

try:
    import fitz  # PyMuPDF
except ImportError:
    try:
        import PyMuPDF as fitz  # Alternative import
    except ImportError:
        fitz = None
        logger.warning("PyMuPDF not available, PDF processing will be disabled")
from app.core.vector_store_simple import Document

logger = logging.getLogger(__name__)

class SimpleDocumentProcessor:
    """Simple document processor without complex dependencies"""
    
    def __init__(self):
        self.chunk_size = 1000
        self.chunk_overlap = 200
    
    def extract_text_from_pdf(self, file_path: str) -> List[Dict[str, Any]]:
        """Extract text from PDF using PyMuPDF"""
        if fitz is None:
            logger.error("PyMuPDF not available - cannot process PDF")
            return []
            
        try:
            doc = fitz.open(file_path)
            pages_data = []
            
            for page_num in range(doc.page_count):
                page = doc.load_page(page_num)
                text = page.get_text()
                
                if text.strip():
                    pages_data.append({
                        "text": text,
                        "page_number": page_num + 1,
                        "metadata": {
                            "file_name": Path(file_path).name,
                            "page_count": doc.page_count
                        }
                    })
            
            doc.close()
            return pages_data
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF {file_path}: {e}")
            return []
    
    def chunk_text(self, text: str, metadata: Dict[str, Any]) -> List[Document]:
        """Simple text chunking"""
        chunks = []
        
        # Simple chunking by character count
        for i in range(0, len(text), self.chunk_size - self.chunk_overlap):
            chunk_text = text[i:i + self.chunk_size]
            
            if chunk_text.strip():
                chunk_metadata = metadata.copy()
                chunk_metadata["chunk_id"] = f"{metadata.get('file_name', 'unknown')}_{i}"
                
                chunks.append(Document(
                    page_content=chunk_text,
                    metadata=chunk_metadata
                ))
        
        return chunks
    
    def process_document(self, file_path: str) -> List[Document]:
        """Process a document and return chunks"""
        try:
            file_ext = Path(file_path).suffix.lower()
            
            if file_ext == '.pdf':
                pages_data = self.extract_text_from_pdf(file_path)
            else:
                logger.warning(f"Unsupported file type: {file_ext}")
                return []
            
            # Combine all pages
            all_text = ""
            combined_metadata = {
                "file_name": Path(file_path).name,
                "processed_at": datetime.utcnow().isoformat()
            }
            
            for page_data in pages_data:
                all_text += page_data["text"] + "\n\n"
                combined_metadata.update(page_data["metadata"])
            
            # Chunk the combined text
            if all_text.strip():
                documents = self.chunk_text(all_text, combined_metadata)
                logger.info(f"Processed {Path(file_path).name}: {len(documents)} chunks")
                return documents
            else:
                logger.warning(f"No text extracted from {file_path}")
                return []
                
        except Exception as e:
            logger.error(f"Error processing document {file_path}: {e}")
            return []