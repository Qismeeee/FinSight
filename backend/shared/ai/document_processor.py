"""
PDF Document Processing Pipeline with RAG Integration.
Fixes the issue where PDF uploads don't work for Q&A.
"""
import asyncio
from typing import List, Dict, Any, Optional
from pathlib import Path
import hashlib
from datetime import datetime
import uuid

import pypdf
import pdfplumber
from PIL import Image
import pytesseract


class PDFProcessor:
    """Process PDF documents for RAG ingestion."""

    def __init__(self):
        self.max_size_mb = 10

    async def extract_text(self, pdf_path: Path) -> Dict[str, Any]:
        """
        Extract text from PDF with metadata.
        Uses multiple methods for robust extraction.
        """
        metadata = {
            "filename": pdf_path.name,
            "file_size_bytes": pdf_path.stat().st_size,
            "page_count": 0,
            "extraction_method": None,
            "has_images": False,
            "title": None,
            "author": None,
            "creation_date": None
        }

        # Check file size
        size_mb = metadata["file_size_bytes"] / (1024 * 1024)
        if size_mb > self.max_size_mb:
            raise ValueError(f"PDF size ({size_mb:.2f}MB) exceeds maximum allowed size ({self.max_size_mb}MB)")

        # Try pypdf first (faster)
        try:
            text_pages = await self._extract_with_pypdf(pdf_path, metadata)
            metadata["extraction_method"] = "pypdf"

            # If pypdf didn't extract much text, try pdfplumber
            total_text = "".join(text_pages)
            if len(total_text.strip()) < 100:
                text_pages = await self._extract_with_pdfplumber(pdf_path, metadata)
                metadata["extraction_method"] = "pdfplumber"

        except Exception as e:
            # Fallback to pdfplumber
            try:
                text_pages = await self._extract_with_pdfplumber(pdf_path, metadata)
                metadata["extraction_method"] = "pdfplumber"
            except Exception as e2:
                raise ValueError(f"Failed to extract text from PDF: {str(e2)}")

        # Combine pages
        full_text = "\n\n--- Page Break ---\n\n".join(text_pages)

        return {
            "text": full_text,
            "pages": text_pages,
            "metadata": metadata
        }

    async def _extract_with_pypdf(self, pdf_path: Path, metadata: Dict[str, Any]) -> List[str]:
        """Extract text using pypdf (fast but less robust)."""
        pages = []

        with open(pdf_path, "rb") as file:
            reader = pypdf.PdfReader(file)

            # Extract metadata
            if reader.metadata:
                metadata["title"] = reader.metadata.get("/Title", "").strip() or None
                metadata["author"] = reader.metadata.get("/Author", "").strip() or None
                creation_date = reader.metadata.get("/CreationDate")
                if creation_date:
                    try:
                        # Parse PDF date format: D:YYYYMMDDHHmmSS
                        date_str = creation_date.replace("D:", "")[:14]
                        metadata["creation_date"] = datetime.strptime(date_str, "%Y%m%d%H%M%S")
                    except:
                        pass

            metadata["page_count"] = len(reader.pages)

            # Extract text from each page
            for page_num, page in enumerate(reader.pages):
                try:
                    text = page.extract_text()
                    if text and text.strip():
                        pages.append(text)
                    else:
                        pages.append("")  # Empty page
                except Exception as e:
                    print(f"Error extracting page {page_num}: {e}")
                    pages.append("")

        return pages

    async def _extract_with_pdfplumber(self, pdf_path: Path, metadata: Dict[str, Any]) -> List[str]:
        """Extract text using pdfplumber (more robust, handles tables)."""
        pages = []

        with pdfplumber.open(pdf_path) as pdf:
            metadata["page_count"] = len(pdf.pages)

            # Extract metadata from first page if not already set
            if not metadata.get("title") and pdf.metadata:
                metadata["title"] = pdf.metadata.get("Title", "").strip() or None
                metadata["author"] = pdf.metadata.get("Author", "").strip() or None

            # Extract text from each page
            for page_num, page in enumerate(pdf.pages):
                try:
                    # Extract regular text
                    text = page.extract_text()

                    # Extract tables if present
                    tables = page.extract_tables()
                    if tables:
                        table_text = self._format_tables(tables)
                        text = f"{text}\n\n{table_text}" if text else table_text

                    # Check for images
                    if page.images:
                        metadata["has_images"] = True

                    pages.append(text or "")

                except Exception as e:
                    print(f"Error extracting page {page_num}: {e}")
                    pages.append("")

        return pages

    def _format_tables(self, tables: List[List[List[str]]]) -> str:
        """Format extracted tables as text."""
        formatted = []

        for table_idx, table in enumerate(tables):
            formatted.append(f"\n[Table {table_idx + 1}]")

            for row in table:
                # Clean and join cells
                clean_row = [str(cell).strip() if cell else "" for cell in row]
                formatted.append(" | ".join(clean_row))

        return "\n".join(formatted)

    async def extract_text_with_ocr(self, pdf_path: Path) -> Dict[str, Any]:
        """
        Extract text from scanned PDFs using OCR.
        This is slower but works for image-based PDFs.
        """
        # This would require pdf2image and pytesseract
        # Implementation for production use
        raise NotImplementedError("OCR extraction not yet implemented")


class DocumentChunker:
    """Chunk documents intelligently for RAG."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_by_semantic_boundaries(self, text: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Chunk text by semantic boundaries (paragraphs, sections).
        Better than arbitrary character splitting.
        """
        chunks = []

        # Split by double newlines (paragraphs)
        paragraphs = text.split("\n\n")

        current_chunk = ""
        chunk_index = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # If adding this paragraph would exceed chunk size, save current chunk
            if len(current_chunk) + len(para) > self.chunk_size and current_chunk:
                chunks.append({
                    "text": current_chunk,
                    "chunk_index": chunk_index,
                    "metadata": {
                        **metadata,
                        "chunk_index": chunk_index,
                        "chunk_size": len(current_chunk)
                    }
                })
                chunk_index += 1

                # Start new chunk with overlap
                if self.chunk_overlap > 0:
                    # Take last N characters for overlap
                    overlap_text = current_chunk[-self.chunk_overlap:]
                    current_chunk = overlap_text + "\n\n" + para
                else:
                    current_chunk = para
            else:
                # Add to current chunk
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para

        # Add final chunk
        if current_chunk:
            chunks.append({
                "text": current_chunk,
                "chunk_index": chunk_index,
                "metadata": {
                    **metadata,
                    "chunk_index": chunk_index,
                    "chunk_size": len(current_chunk)
                }
            })

        return chunks


class DocumentIndexer:
    """Index documents into vector store with proper metadata."""

    def __init__(self, rag_pipeline):
        self.rag_pipeline = rag_pipeline
        self.pdf_processor = PDFProcessor()
        self.chunker = DocumentChunker()

    async def index_pdf(
        self,
        pdf_path: Path,
        user_id: Optional[str] = None,
        is_user_document: bool = False
    ) -> Dict[str, Any]:
        """
        Complete PDF indexing pipeline.
        Returns indexing results with chunk count and vector IDs.
        """
        try:
            # 1. Extract text from PDF
            extraction_result = await self.pdf_processor.extract_text(pdf_path)

            # 2. Prepare metadata
            metadata = extraction_result["metadata"]
            metadata.update({
                "id": str(uuid.uuid4()),
                "source_type": "user_pdf" if is_user_document else "curated_pdf",
                "user_id": user_id,
                "indexed_at": datetime.utcnow().isoformat()
            })

            # 3. Chunk the text
            chunks = self.chunker.chunk_by_semantic_boundaries(
                extraction_result["text"],
                metadata
            )

            # 4. Add chunks to vector store
            chunk_ids = []
            for chunk_data in chunks:
                doc_ids = await self.rag_pipeline.add_content(
                    content=chunk_data["text"],
                    metadata=chunk_data["metadata"]
                )
                chunk_ids.extend(doc_ids)

            return {
                "success": True,
                "document_id": metadata["id"],
                "chunk_count": len(chunks),
                "vector_ids": chunk_ids,
                "metadata": metadata
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "document_id": None
            }

    async def index_educational_content(
        self,
        content: str,
        title: str,
        author: Optional[str],
        source: str,
        category: str,
        url: Optional[str] = None,
        publication_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Index curated educational content.
        This is for the main knowledge base.
        """
        try:
            # Prepare metadata
            content_id = str(uuid.uuid4())
            metadata = {
                "id": content_id,
                "title": title,
                "author": author,
                "source": source,
                "category": category,
                "url": url,
                "publication_date": publication_date.isoformat() if publication_date else None,
                "source_type": "educational_content",
                "indexed_at": datetime.utcnow().isoformat()
            }

            # Chunk the content
            chunks = self.chunker.chunk_by_semantic_boundaries(content, metadata)

            # Add to vector store
            chunk_ids = []
            for chunk_data in chunks:
                doc_ids = await self.rag_pipeline.add_content(
                    content=chunk_data["text"],
                    metadata=chunk_data["metadata"]
                )
                chunk_ids.extend(doc_ids)

            return {
                "success": True,
                "content_id": content_id,
                "chunk_count": len(chunks),
                "vector_ids": chunk_ids
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "content_id": None
            }


class DocumentValidator:
    """Validate uploaded documents before processing."""

    def __init__(self):
        self.allowed_extensions = [".pdf", ".txt", ".md"]
        self.max_size_mb = 10

    def validate_file(self, file_path: Path) -> Dict[str, Any]:
        """
        Validate file before processing.
        Returns validation result with errors if any.
        """
        errors = []

        # Check if file exists
        if not file_path.exists():
            errors.append("File does not exist")
            return {"valid": False, "errors": errors}

        # Check file extension
        if file_path.suffix.lower() not in self.allowed_extensions:
            errors.append(
                f"Invalid file type. Allowed types: {', '.join(self.allowed_extensions)}"
            )

        # Check file size
        size_mb = file_path.stat().st_size / (1024 * 1024)
        if size_mb > self.max_size_mb:
            errors.append(
                f"File size ({size_mb:.2f}MB) exceeds maximum allowed size ({self.max_size_mb}MB)"
            )

        # Check if file is readable
        try:
            with open(file_path, "rb") as f:
                f.read(1024)  # Try reading first 1KB
        except Exception as e:
            errors.append(f"File is not readable: {str(e)}")

        # PDF-specific validation
        if file_path.suffix.lower() == ".pdf" and not errors:
            try:
                with open(file_path, "rb") as f:
                    header = f.read(5)
                    if header != b"%PDF-":
                        errors.append("File is not a valid PDF")
            except Exception as e:
                errors.append(f"PDF validation failed: {str(e)}")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "file_size_mb": size_mb,
            "file_type": file_path.suffix.lower()
        }
