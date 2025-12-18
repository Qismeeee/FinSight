#!/usr/bin/env python3
"""
Ingest documents using HuggingFace Inference API for embeddings.
No local torch/sentence-transformers required.
Uses Docling/PyMuPDF for parsing.

Usage:
    cd services/fin-ed
    python scripts/ingest_hf_api.py

Requires: HF_TOKEN or HUGGINGFACE_TOKEN environment variable
Or uses public models (may have rate limits)
"""

import asyncio
import os
import sys
import logging
import hashlib
import requests
from pathlib import Path
from datetime import datetime
from typing import List

# Set environment variables
os.environ.setdefault('DATABASE_URL', 'postgresql+asyncpg://finsight:finsight123@localhost:5555/finsight')
os.environ.setdefault('SECRET_KEY', 'development-secret-key-at-least-32-chars-long')

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

import asyncpg

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Config
EMBEDDING_MODEL = "intfloat/multilingual-e5-base"
EMBEDDING_DIM = 768
HF_API_URL = f"https://router.huggingface.co/hf-inference/pipeline/feature-extraction/{EMBEDDING_MODEL}"
DATABASE_URL = os.environ['DATABASE_URL'].replace('+asyncpg', '').replace('+psycopg', '')
KNOWLEDGE_PATH = Path("e:/Finance_Project/knowledge/financial_docs")


class HuggingFaceEmbedder:
    def __init__(self):
        self.token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")
        self.headers = {}
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
            logger.info("Using HuggingFace API with token")
        else:
            logger.warning("No HF_TOKEN, using public API (may have rate limits)")
    
    def embed_documents(self, texts: List[str], batch_size: int = 10) -> List[List[float]]:
        """Embed texts using HuggingFace Inference API."""
        all_embeddings = []
        
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i+batch_size]
            # Add prefix for e5 models
            batch_with_prefix = [f"passage: {t}" for t in batch]
            
            response = requests.post(
                HF_API_URL,
                headers=self.headers,
                json={"inputs": batch_with_prefix, "options": {"wait_for_model": True}}
            )
            
            if response.status_code != 200:
                logger.error(f"HF API error: {response.status_code} - {response.text}")
                raise Exception(f"HuggingFace API error: {response.text}")
            
            embeddings = response.json()
            
            # Handle nested response format
            for emb in embeddings:
                if isinstance(emb[0], list):
                    # Mean pooling for token embeddings
                    import numpy as np
                    emb = np.mean(emb, axis=0).tolist()
                all_embeddings.append(emb)
        
        return all_embeddings


def parse_pdf_simple(file_path: Path) -> dict:
    """Simple PDF parsing using PyMuPDF."""
    try:
        import fitz  # PyMuPDF
        
        doc = fitz.open(str(file_path))
        total_pages = len(doc)
        chunks = []
        
        for page_num in range(total_pages):
            page = doc[page_num]
            text = page.get_text()
            if text.strip():
                # Split into smaller chunks (~500 chars)
                words = text.split()
                current_chunk = []
                current_len = 0
                
                for word in words:
                    current_chunk.append(word)
                    current_len += len(word) + 1
                    
                    if current_len >= 500:
                        chunk_text = ' '.join(current_chunk)
                        if len(chunk_text) > 100:
                            chunks.append({
                                "text": chunk_text,
                                "page_number": page_num + 1
                            })
                        current_chunk = []
                        current_len = 0
                
                if current_chunk:
                    chunk_text = ' '.join(current_chunk)
                    if len(chunk_text) > 100:
                        chunks.append({
                            "text": chunk_text,
                            "page_number": page_num + 1
                        })
        
        doc.close()
        
        return {
            "title": file_path.stem,
            "file_type": "pdf",
            "total_pages": total_pages,
            "chunks": chunks
        }
    except Exception as e:
        logger.error(f"Error parsing {file_path}: {e}")
        return None


async def ensure_schema(pool: asyncpg.Pool):
    """Ensure fin_ed schema has correct embedding dimension."""
    async with pool.acquire() as conn:
        # Check current dimension
        result = await conn.fetchval("""
            SELECT atttypmod FROM pg_attribute 
            WHERE attrelid = 'fin_ed.chunks'::regclass 
            AND attname = 'embedding'
        """)
        
        # atttypmod for vector is dim + 4
        current_dim = (result - 4) if result and result > 4 else 768
        logger.info(f"Current embedding dimension: {current_dim}")
        
        if current_dim != EMBEDDING_DIM:
            logger.info(f"Updating embedding dimension to {EMBEDDING_DIM}...")
            await conn.execute("ALTER TABLE fin_ed.chunks DROP COLUMN IF EXISTS embedding")
            await conn.execute(f"ALTER TABLE fin_ed.chunks ADD COLUMN embedding VECTOR({EMBEDDING_DIM})")
            await conn.execute("DROP INDEX IF EXISTS idx_chunks_embedding_ivfflat")
            logger.info(f"✅ Updated embedding dimension to {EMBEDDING_DIM}")


async def ingest_documents():
    """Main ingestion function."""
    start_time = datetime.now()
    
    # Get documents
    docs = list(KNOWLEDGE_PATH.glob("*.pdf"))
    logger.info(f"📂 Found {len(docs)} PDF documents")
    
    if not docs:
        logger.error("❌ No documents found")
        return
    
    # Connect to database
    pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=10)
    logger.info("✅ Connected to PostgreSQL")
    
    # Ensure schema
    await ensure_schema(pool)
    
    # Initialize embedder
    embedder = HuggingFaceEmbedder()
    logger.info("✅ HuggingFace embedder initialized")
    
    # Process documents
    total_chunks = 0
    successful_docs = 0
    
    for i, doc_path in enumerate(docs, 1):
        logger.info(f"[{i}/{len(docs)}] Processing: {doc_path.name}")
        
        try:
            # Parse PDF
            parsed = parse_pdf_simple(doc_path)
            if not parsed or not parsed.get("chunks"):
                logger.warning(f"⚠️ No chunks from {doc_path.name}")
                continue
            
            chunks = parsed["chunks"]
            texts = [c["text"] for c in chunks]
            
            logger.info(f"   📄 {len(texts)} chunks")
            
            # Generate embeddings
            embeddings = embedder.embed_documents(texts)
            logger.info(f"   🔢 {len(embeddings)} embeddings generated")
            
            # Compute content hash
            content_hash = hashlib.sha256("".join(texts).encode()).hexdigest()
            
            async with pool.acquire() as conn:
                # Upsert document
                doc_id = await conn.fetchval("""
                    INSERT INTO fin_ed.documents (external_id, title, file_path, file_type, source_type, language, content_hash, status)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (external_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        content_hash = EXCLUDED.content_hash,
                        status = EXCLUDED.status,
                        updated_at = NOW()
                    RETURNING id
                """, str(doc_path), parsed["title"], str(doc_path), "pdf", "pdf", "vi", content_hash, "processing")
                
                # Delete old chunks
                await conn.execute("DELETE FROM fin_ed.chunks WHERE document_id = $1", doc_id)
                
                # Insert new chunks
                for j, (text, embedding) in enumerate(zip(texts, embeddings)):
                    text_hash = hashlib.sha256(text.encode()).hexdigest()
                    embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'
                    
                    await conn.execute("""
                        INSERT INTO fin_ed.chunks (document_id, chunk_index, page_number, text, text_hash, embedding)
                        VALUES ($1, $2, $3, $4, $5, $6::vector)
                    """, doc_id, j, chunks[j].get("page_number"), text, text_hash, embedding_str)
                
                # Update document stats
                await conn.execute("""
                    UPDATE fin_ed.documents SET total_chunks = $2, status = 'completed', indexed_at = NOW()
                    WHERE id = $1
                """, doc_id, len(texts))
            
            total_chunks += len(texts)
            successful_docs += 1
            logger.info(f"   ✅ Indexed {len(texts)} chunks")
            
        except Exception as e:
            logger.error(f"   ❌ Failed: {e}")
            continue
    
    # Build vector index
    logger.info("🔨 Building vector index...")
    async with pool.acquire() as conn:
        count = await conn.fetchval("SELECT COUNT(*) FROM fin_ed.chunks")
        if count > 0:
            lists = max(10, count // 1000)
            await conn.execute("DROP INDEX IF EXISTS idx_chunks_embedding_ivfflat")
            await conn.execute(f"""
                CREATE INDEX idx_chunks_embedding_ivfflat 
                ON fin_ed.chunks USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = {lists})
            """)
            await conn.execute("ANALYZE fin_ed.chunks")
    
    await pool.close()
    
    # Summary
    duration = (datetime.now() - start_time).total_seconds()
    logger.info("=" * 60)
    logger.info(f"📊 INGESTION COMPLETE")
    logger.info(f"   Documents: {successful_docs}/{len(docs)}")
    logger.info(f"   Chunks: {total_chunks}")
    logger.info(f"   Duration: {duration:.1f}s")
    logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(ingest_documents())
