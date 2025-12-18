import asyncpg
import logging
import asyncio
import os
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timezone
import json
from .utils import compute_text_hash

logger = logging.getLogger(__name__)


def create_pgvector_store_from_settings(database_url: str, settings) -> "PgVectorStore":
    """
    Factory function to create PgVectorStore with settings from config.

    Args:
        database_url: PostgreSQL connection URL
        settings: Settings object with ASYNCPG_* attributes

    Returns:
        Configured PgVectorStore instance
    """
    return PgVectorStore(
        database_url=database_url,
        min_pool_size=getattr(settings, 'ASYNCPG_MIN_POOL_SIZE', 1),
        max_pool_size=getattr(settings, 'ASYNCPG_MAX_POOL_SIZE', 20),
        command_timeout=getattr(settings, 'ASYNCPG_COMMAND_TIMEOUT', 60),
        connection_timeout=getattr(settings, 'ASYNCPG_CONNECTION_TIMEOUT', 30)
    )


class PgVectorStore:
    """
    Low-level PostgreSQL vector store using asyncpg for optimal performance.
    Handles document and chunk storage with vector similarity search.
    """

    def __init__(
        self,
        database_url: str,
        min_pool_size: int = 1,
        max_pool_size: int = 20,
        command_timeout: int = 60,
        connection_timeout: int = 30
    ):
        """
        Initialize vector store.

        Args:
            database_url: PostgreSQL connection URL (postgresql://user:pass@host:port/db)
            min_pool_size: Minimum connection pool size
            max_pool_size: Maximum connection pool size
            command_timeout: Command timeout in seconds
            connection_timeout: Connection timeout in seconds
        """
        self.database_url = database_url
        self.min_pool_size = min_pool_size
        self.max_pool_size = max_pool_size
        self.command_timeout = command_timeout
        self.connection_timeout = connection_timeout
        self.pool: Optional[asyncpg.Pool] = None
        # If pgvector extension/type isn't available in the connected database,
        # dense search must be disabled (FTS-only fallback).
        self._pgvector_available: Optional[bool] = None

    async def connect(self, max_retries: int = 3, retry_delay: float = 1.0):
        """
        Establish connection pool with retry logic and proper timeouts.

        Args:
            max_retries: Maximum number of connection retry attempts
            retry_delay: Delay between retries in seconds
        """
        if not self.pool:
            last_error = None
            # Force public in search_path so `vector` type always resolves even if role search_path is misconfigured.
            # Keep DB schema first for any unqualified table refs (most queries already schema-qualify).
            db_schema = os.getenv("DB_SCHEMA", "fin_ed")
            server_settings = {"search_path": f"{db_schema},public"}
            for attempt in range(max_retries):
                try:
                    self.pool = await asyncpg.create_pool(
                        self.database_url,
                        min_size=self.min_pool_size,
                        max_size=self.max_pool_size,
                        command_timeout=self.command_timeout,
                        timeout=self.connection_timeout,
                        server_settings=server_settings,
                    )
                    logger.info(
                        f"✅ PgVectorStore connection pool created "
                        f"(min={self.min_pool_size}, max={self.max_pool_size})"
                    )
                    # Detect pgvector availability once per process to avoid noisy errors later.
                    await self._detect_pgvector()
                    return
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:
                        logger.warning(
                            f"Connection attempt {attempt + 1}/{max_retries} failed: {e}. "
                            f"Retrying in {retry_delay}s..."
                        )
                        await asyncio.sleep(retry_delay)
                    else:
                        logger.error(
                            f"Failed to create connection pool after {max_retries} attempts: {e}"
                        )
            raise ConnectionError(
                f"Failed to connect to database after {max_retries} attempts") from last_error

    async def _detect_pgvector(self) -> None:
        """
        Detect whether pgvector is available in the current database.

        Why: Docker volumes are persistent; if the DB was initialized before init scripts
        added pgvector (or init scripts didn't run), the `vector` type won't exist and
        dense retrieval will crash with: type "vector" does not exist.
        """
        if self._pgvector_available is not None:
            return

        if not self.pool:
            self._pgvector_available = False
            return

        try:
            async with self.pool.acquire() as conn:
                # `vector` type exists only when pgvector extension is installed in this DB
                exists = await conn.fetchval(
                    "SELECT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'vector')"
                )
                self._pgvector_available = bool(exists)

            if self._pgvector_available:
                logger.info(
                    "✅ pgvector is available (dense retrieval enabled)")
            else:
                logger.warning(
                    "⚠️ pgvector is NOT available in this database (dense retrieval disabled; FTS-only fallback). "
                    "Fix by running: CREATE EXTENSION IF NOT EXISTS vector;"
                )
        except Exception as e:
            # Fail soft: do not crash service startup due to extension check.
            self._pgvector_available = False
            logger.warning(
                f"⚠️ Failed to detect pgvector availability; disabling dense retrieval. Error: {e}")

    async def close(self):
        """Close connection pool"""
        if self.pool:
            await self.pool.close()
            logger.info("Connection pool closed")
        self._pgvector_available = None

    async def _ensure_tables(self):
        """Ensure required tables exist (using fin_ed schema from init scripts)"""
        async with self.pool.acquire() as conn:
            # Extensions are created by init script (00_roles_and_schemas.sql) with superuser
            # Schema and tables are created by init scripts - user doesn't have permission to create schema
            # Just verify tables exist
            try:
                result = await conn.fetchval("""
                    SELECT COUNT(*) 
                    FROM information_schema.tables 
                    WHERE table_schema = 'fin_ed' 
                    AND table_name IN ('documents', 'chunks')
                """)
                if result == 2:
                    logger.info("✅ Database fin_ed schema and tables verified")
                else:
                    logger.warning(
                        f"⚠️ fin_ed tables not found. Expected 2, found {result}")
            except Exception as e:
                logger.warning(f"⚠️ Could not verify fin_ed tables: {e}")

    async def upsert_document(self, doc_meta: Dict) -> int:
        """
        Legacy upsert method (backward compatible).
        Use upsert_document_v2() for versioning support.

        Args:
            doc_meta: Document metadata

        Returns:
            Document ID (primary key)
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            result = await conn.fetchrow("""
                INSERT INTO fin_ed.documents
                    (external_id, title, file_path, source_type, language, file_size, metadata, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (external_id)
                DO UPDATE SET
                    title = EXCLUDED.title,
                    file_path = EXCLUDED.file_path,
                    source_type = EXCLUDED.source_type,
                    language = EXCLUDED.language,
                    file_size = EXCLUDED.file_size,
                    metadata = EXCLUDED.metadata,
                    updated_at = EXCLUDED.updated_at
                RETURNING id
            """,
                                         doc_meta.get('external_id'),
                                         doc_meta.get('title'),
                                         doc_meta.get('file_path'),
                                         doc_meta.get('source_type', 'pdf'),
                                         doc_meta.get('language', 'vi'),
                                         doc_meta.get('file_size'),
                                         json.dumps(
                                             doc_meta.get('metadata', {})),
                                         datetime.now(timezone.utc)
                                         )

            doc_id = result['id']
            logger.info(
                f"✅ Upserted document ID {doc_id}: {doc_meta.get('title')}")
            return doc_id

    async def upsert_document_v2(self, doc_meta: Dict) -> Tuple[int, bool]:
        """
        Version-aware upsert with content hash tracking.

        Args:
            doc_meta: Document metadata with keys:
                - external_id: Unique document identifier (required)
                - title: Document title
                - file_path: Path to source file or URL
                - file_type: File extension (pdf, docx, html, etc.)
                - file_size: Size in bytes
                - total_pages: Number of pages (for PDFs)
                - source_type: Source type (pdf, web_scrape, api, etc.)
                - language: Document language (vi, en, multi)
                - status: Processing status (processing, completed, failed)
                - content_hash: SHA256 hash of content for change detection
                - metadata: Additional metadata (JSONB)

        Returns:
            Tuple of (document_id, content_changed: bool)
        """
        await self.connect()

        external_id = doc_meta.get("external_id")
        if not external_id:
            raise ValueError("external_id is required for upsert_document_v2")

        content_hash = doc_meta.get("content_hash")

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                # Check if document exists
                existing = await conn.fetchrow("""
                    SELECT id, content_hash, version
                    FROM fin_ed.documents
                    WHERE external_id = $1
                """, external_id)

                now = datetime.now(timezone.utc)

                if existing is None:
                    # New document: insert with version=1
                    row = await conn.fetchrow("""
                        INSERT INTO fin_ed.documents
                            (external_id, title, file_path, file_type, file_size,
                             total_pages, metadata, source_type, language, status,
                             content_hash, version, updated_at)
                        VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9, $10, $11, 1, $12)
                        RETURNING id, version
                    """,
                                              external_id,
                                              doc_meta.get("title"),
                                              doc_meta.get("file_path"),
                                              doc_meta.get("file_type"),
                                              doc_meta.get("file_size"),
                                              doc_meta.get("total_pages"),
                                              json.dumps(
                                                  doc_meta.get("metadata", {})),
                                              doc_meta.get(
                                                  "source_type", "pdf"),
                                              doc_meta.get("language", "vi"),
                                              doc_meta.get(
                                                  "status", "processing"),
                                              content_hash,
                                              now
                                              )
                    logger.info(
                        f"✅ Created new document ID {row['id']}: {doc_meta.get('title')}")
                    return row["id"], True  # New doc = content changed

                # Existing document: check content_hash
                doc_id = existing["id"]
                old_hash = existing["content_hash"]
                old_version = existing["version"] or 1

                content_changed = content_hash and old_hash != content_hash
                new_version = old_version + 1 if content_changed else old_version

                # Update document metadata
                row = await conn.fetchrow("""
                    UPDATE fin_ed.documents
                    SET title = $2,
                        file_path = $3,
                        file_type = $4,
                        file_size = $5,
                        total_pages = $6,
                        metadata = $7::jsonb,
                        source_type = $8,
                        language = $9,
                        status = $10,
                        content_hash = $11,
                        version = $12,
                        updated_at = $13
                    WHERE external_id = $1
                    RETURNING id, version
                """,
                                          external_id,
                                          doc_meta.get("title"),
                                          doc_meta.get("file_path"),
                                          doc_meta.get("file_type"),
                                          doc_meta.get("file_size"),
                                          doc_meta.get("total_pages"),
                                          json.dumps(
                                              doc_meta.get("metadata", {})),
                                          doc_meta.get("source_type", "pdf"),
                                          doc_meta.get("language", "vi"),
                                          doc_meta.get("status", "processing"),
                                          content_hash,
                                          new_version,
                                          now
                                          )

                if content_changed:
                    logger.info(
                        f"✅ Updated document ID {doc_id}: {doc_meta.get('title')} (v{old_version} → v{new_version})")
                else:
                    logger.info(
                        f"📋 Document unchanged ID {doc_id}: {doc_meta.get('title')} (v{new_version})")

                return row["id"], content_changed

    async def get_chunk_hashes_for_document(self, doc_id: int) -> Dict[str, int]:
        """
        Get existing chunk text_hash values for a document.

        Args:
            doc_id: Document ID

        Returns:
            Mapping of text_hash -> chunk_id
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, text_hash
                FROM fin_ed.chunks
                WHERE document_id = $1
                """,
                doc_id,
            )

        hashes: Dict[str, int] = {}
        for row in rows:
            text_hash = row["text_hash"]
            if text_hash:
                hashes[text_hash] = row["id"]

        logger.info(
            f"📋 Loaded {len(hashes)} existing chunk hashes for document ID {doc_id}"
        )
        return hashes

    async def incremental_update_chunks(
        self,
        doc_id: int,
        new_chunk_hashes: List[str],
        new_chunks: List[str],
        new_embeddings: List[List[float]],
        new_metadata: Optional[List[Dict]] = None,
    ) -> Dict[str, int]:
        """
        Incrementally update chunks for a document.

        - Deletes chunks whose text_hash is NOT in new_chunk_hashes
        - Inserts provided new_chunks with embeddings and metadata

        Args:
            doc_id: Document ID
            new_chunk_hashes: All text_hash values for the new document version
            new_chunks: Texts for NEW chunks that were not present before
            new_embeddings: Embeddings for new_chunks (same order/length)
            new_metadata: Optional metadata list for new_chunks (same length)

        Returns:
            Dict with counts: {"inserted": int, "deleted": int}
        """
        await self.connect()

        if new_chunks and len(new_chunks) != len(new_embeddings):
            raise ValueError(
                "new_chunks and new_embeddings must have same length")
        if new_metadata and len(new_metadata) != len(new_chunks):
            raise ValueError("new_metadata must match new_chunks length")

        deleted_count = 0

        try:
            async with self.pool.acquire() as conn:
                if not new_chunk_hashes:
                    result = await conn.execute(
                        "DELETE FROM fin_ed.chunks WHERE document_id = $1",
                        doc_id,
                    )
                else:
                    result = await conn.execute(
                        """
                        DELETE FROM fin_ed.chunks
                        WHERE document_id = $1
                          AND NOT (text_hash = ANY($2::text[]))
                        """,
                        doc_id,
                        new_chunk_hashes,
                    )

                deleted_count = int(result.split()[-1]) if result else 0

            logger.info(
                f"🗑️  Incremental delete removed {deleted_count} obsolete chunks "
                f"for document ID {doc_id}"
            )
        except Exception as e:
            logger.error(
                f"Failed to delete obsolete chunks for document ID {doc_id}: {e}",
                exc_info=True,
            )
            raise

        inserted_count = 0
        if new_chunks:
            try:
                inserted_ids = await self.insert_chunks(
                    doc_id=doc_id,
                    chunks=new_chunks,
                    embeddings=new_embeddings,
                    metadata=new_metadata,
                )
                inserted_count = len(inserted_ids)
            except Exception as e:
                logger.error(
                    f"Failed to insert new chunks for document ID {doc_id}: {e}",
                    exc_info=True,
                )
                raise

        logger.info(
            f"✅ Incremental chunk update for document ID {doc_id}: "
            f"{inserted_count} inserted, {deleted_count} deleted"
        )

        return {"inserted": inserted_count, "deleted": deleted_count}

    async def delete_chunks_for_document(self, doc_id: int) -> int:
        """
        Delete all chunks for a document (for replace-in-place strategy).

        Args:
            doc_id: Document ID

        Returns:
            Number of chunks deleted
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM fin_ed.chunks WHERE document_id = $1", doc_id
            )
            # Extract row count from result string "DELETE N"
            deleted_count = int(result.split()[-1]) if result else 0
            logger.info(
                f"🗑️  Deleted {deleted_count} chunks for document ID {doc_id}")
            return deleted_count

    async def update_document_stats(
        self,
        doc_id: int,
        total_chunks: int,
        total_tokens: Optional[int] = None,
        status: str = "completed"
    ):
        """
        Update document statistics after processing.

        Args:
            doc_id: Document ID
            total_chunks: Total number of chunks created
            total_tokens: Approximate total tokens
            status: Processing status (completed, failed, etc.)
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            await conn.execute("""
                UPDATE fin_ed.documents
                SET total_chunks = $2,
                    total_tokens = $3,
                    status = $4,
                    indexed_at = $5,
                    updated_at = $5
                WHERE id = $1
            """, doc_id, total_chunks, total_tokens, status, datetime.now(timezone.utc))

            logger.info(
                f"📊 Updated stats for document ID {doc_id}: {total_chunks} chunks, status={status}")

    async def insert_chunks(
        self,
        doc_id: int,
        chunks: List[str],
        embeddings: List[List[float]],
        metadata: Optional[List[Dict]] = None
    ) -> List[int]:
        """
        Batch insert chunks with deduplication by text_hash.

        Args:
            doc_id: Document ID
            chunks: List of text chunks
            embeddings: List of embedding vectors
            metadata: Optional list of metadata dicts per chunk

        Returns:
            List of inserted chunk IDs
        """
        await self.connect()

        if not chunks or not embeddings:
            return []

        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have same length")

        if metadata and len(metadata) != len(chunks):
            raise ValueError("metadata must match chunks length")

        # Prepare batch data
        chunk_data = []
        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            text_hash = compute_text_hash(chunk)
            chunk_meta = metadata[i] if metadata else {}

            # Chuyển embedding list -> chuỗi chuẩn pgvector (e.g. "[0.1,0.2,...]") để tránh lỗi
            # "expected str, got list" từ asyncpg và để Postgres cast sang type vector.
            embedding_str = "[" + \
                ",".join(f"{float(x):.8f}" for x in embedding) + "]"

            chunk_data.append((
                doc_id,
                chunk,
                text_hash,
                embedding_str,
                json.dumps(chunk_meta),
                chunk_meta.get('chunk_index', i),
                chunk_meta.get('page_number')
            ))

        inserted_ids = []
        async with self.pool.acquire() as conn:
            # Use transaction for batch insert
            async with conn.transaction():
                for data in chunk_data:
                    try:
                        result = await conn.fetchrow("""
                            INSERT INTO fin_ed.chunks 
                                (document_id, text, text_hash, embedding, metadata, chunk_index, page_number)
                            VALUES ($1, $2, $3, $4::vector, $5, $6, $7)
                            ON CONFLICT (document_id, text_hash) DO NOTHING
                            RETURNING id
                        """, *data)

                        if result:
                            inserted_ids.append(result['id'])
                    except Exception as e:
                        logger.error(f"Error inserting chunk: {e}")
                        continue

        logger.info(
            f"✅ Inserted {len(inserted_ids)}/{len(chunks)} chunks for document {doc_id}")
        return inserted_ids

    async def search_dense(
        self,
        query_embedding: List[float],
        k: int = 50,
        filters: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Vector similarity search using cosine distance.

        Args:
            query_embedding: Query vector
            k: Number of results to return (default: 50, should come from config)
            filters: Optional filters supporting both chunk and document fields:
                - document_id: Filter by document ID (chunk field)
                - page_number: Filter by page number (chunk field)
                - source_type: Filter by source type (document field, e.g., 'kb', 'policy', 'course')
                - knowledge_base_id: Filter by knowledge base ID (document metadata)
                - language: Filter by language (document field, e.g., 'vi', 'en')
                - status: Filter by document status (document field, e.g., 'completed')

        Returns:
            List of dicts with keys: id, document_id, text, metadata, score, title, external_id
        """
        await self.connect()

        # If pgvector isn't installed in the current DB, skip dense search entirely.
        # Note: _pgvector_available is set by _detect_pgvector() during connect()
        if self._pgvector_available is False:
            logger.debug(
                "Skipping dense search: pgvector not available (FTS-only fallback)")
            return []

        # IMPORTANT:
        # ----------
        # In practice our asyncpg connection treats the `vector` argument position as `text`
        # unless a custom codec is registered. Passing a bare Python `list[float]` here makes
        # asyncpg try to encode it as text and explode with:
        #   TypeError: expected str, got list
        #
        # We avoid this by explicitly converting the embedding to the canonical pgvector
        # literal form (e.g. "[0.1,0.2,...]") and letting Postgres cast from text via `::vector`.
        embedding_str = "[" + \
            ",".join(f"{float(x):.8f}" for x in query_embedding) + "]"
        
        # Get query embedding dimension to filter chunks with matching dimension
        query_dim = len(query_embedding)

        # Mapping of filter keys to their table aliases and column names
        document_filters = {'source_type',
                            'language', 'status', 'knowledge_base_id'}
        chunk_filters = {'document_id', 'page_number', 'chunk_index'}

        # Build WHERE clause from filters
        # IMPORTANT: Filter chunks by embedding dimension to avoid dimension mismatch errors
        # Only query chunks that have the same dimension as the query embedding
        # Use pgvector's vector_dims() function to get the dimension of stored vectors
        where_clauses = [f"vector_dims(c.embedding) = {query_dim}"]
        params = [embedding_str, k]
        param_idx = 3

        if filters:
            for key, value in filters.items():
                if value is None:
                    continue

                if key == 'knowledge_base_id':
                    # Knowledge base ID is stored in document metadata JSONB
                    where_clauses.append(
                        f"d.metadata->>'knowledge_base_id' = ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key in document_filters:
                    # Document-level filter
                    where_clauses.append(f"d.{key} = ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key in chunk_filters:
                    # Chunk-level filter
                    where_clauses.append(f"c.{key} = ${param_idx}")
                    params.append(value)
                    param_idx += 1
                # Time range filters for chunks
                elif key == 'created_at_gte':
                    where_clauses.append(f"c.created_at >= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key == 'created_at_lte':
                    where_clauses.append(f"c.created_at <= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                # Time range filters for document metadata (news articles)
                elif key == 'published_at_gte':
                    where_clauses.append(
                        f"(d.metadata->>'published_date')::timestamptz >= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key == 'published_at_lte':
                    where_clauses.append(
                        f"(d.metadata->>'published_date')::timestamptz <= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                else:
                    logger.warning(f"Unknown filter key: {key}, ignoring")

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        query = f"""
            SELECT 
                c.id,
                c.document_id,
                c.text,
                c.metadata,
                c.page_number,
                c.chunk_index,
                d.title,
                d.external_id,
                d.source_type,
                d.language,
                1 - (c.embedding <=> $1::vector) as dense_score
            FROM fin_ed.chunks c
            JOIN fin_ed.documents d ON c.document_id = d.id
            {where_sql}
            ORDER BY c.embedding <=> $1::vector
            LIMIT $2
        """

        async with self.pool.acquire() as conn:
            try:
                rows = await conn.fetch(query, *params)
            except asyncpg.PostgresConnectionError as e:
                # Connection error - retry once
                logger.warning(
                    f"Connection error during dense search: {e}. Retrying...")
                try:
                    await asyncio.sleep(0.5)
                    rows = await conn.fetch(query, *params)
                except Exception as retry_error:
                    logger.error(f"Retry failed: {retry_error}")
                    raise
            except Exception as e:
                # Handle missing pgvector gracefully (common when DB volume was initialized
                # without `CREATE EXTENSION vector;`).
                msg = str(e)
                if "type \"vector\" does not exist" in msg or "UndefinedObjectError" in type(e).__name__:
                    self._pgvector_available = False
                    logger.warning(
                        "⚠️ Dense search failed because pgvector is not available. "
                        "Disabling dense retrieval and falling back to FTS-only."
                    )
                    return []
                # Handle dimension mismatch errors gracefully
                if "different vector dimensions" in msg or "dimension" in msg.lower():
                    logger.warning(
                        f"⚠️ Dense search failed due to dimension mismatch: {msg}. "
                        f"Query embedding dimension: {query_dim}. "
                        "This usually means the embedding model changed or database has mixed dimensions. "
                        "Skipping dense retrieval and falling back to FTS-only. "
                        "To fix: re-index documents with the current embedding model or migrate existing embeddings."
                    )
                    # Try to get actual dimensions in DB for diagnostic info
                    try:
                        async with self.pool.acquire() as diag_conn:
                            dims = await diag_conn.fetch("""
                                SELECT DISTINCT vector_dims(embedding) as dim, COUNT(*) as cnt
                                FROM fin_ed.chunks
                                GROUP BY vector_dims(embedding)
                                ORDER BY cnt DESC
                            """)
                            if dims:
                                dim_info = ", ".join(f"{row['dim']}D: {row['cnt']} chunks" for row in dims)
                                logger.info(f"📊 Database contains embeddings with dimensions: {dim_info}")
                    except Exception as diag_e:
                        logger.debug(f"Could not get dimension diagnostics: {diag_e}")
                    return []
                raise

        results = []
        for row in rows:
            dense_score = row['dense_score']
            # Skip rows with NULL score (can happen if embedding is NULL)
            if dense_score is None:
                logger.warning(
                    f"Skipping chunk id={row['id']} with NULL dense_score")
                continue
            score = float(dense_score)
            results.append({
                'id': row['id'],
                'document_id': row['document_id'],
                'text': row['text'],
                'metadata': row['metadata'],
                'page_number': row['page_number'],
                'chunk_index': row['chunk_index'],
                'title': row['title'],
                'external_id': row['external_id'],
                'source_type': row['source_type'],
                'language': row['language'],
                'score': score,
                'dense_score': score,  # For HybridRetriever.get_retrieval_stats
            })

        logger.info(
            f"Dense search returned {len(results)} results (filters: {filters})")
        return results

    async def search_fts(
        self,
        query: str,
        k: int = 30,
        filters: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Full-text search using PostgreSQL FTS.

        Args:
            query: Search query string
            k: Number of results
            filters: Optional filters (same as search_dense):
                - document_id, page_number, source_type, language, status, knowledge_base_id
                - created_at_gte, created_at_lte: chunk creation time range
                - published_at_gte, published_at_lte: document published_date in metadata

        Returns:
            List of dicts with keys: id, document_id, text, metadata, score, title, external_id
        """
        await self.connect()

        # Mapping of filter keys to their table aliases and column names
        document_filters = {'source_type',
                            'language', 'status', 'knowledge_base_id'}
        chunk_filters = {'document_id', 'page_number', 'chunk_index'}

        # Build WHERE clause - always include FTS match
        where_clauses = [
            "to_tsvector('simple', c.text) @@ plainto_tsquery('simple', $1)"]
        params = [query, k]
        param_idx = 3

        if filters:
            for key, value in filters.items():
                if value is None:
                    continue

                if key == 'knowledge_base_id':
                    where_clauses.append(
                        f"d.metadata->>'knowledge_base_id' = ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key in document_filters:
                    where_clauses.append(f"d.{key} = ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key in chunk_filters:
                    where_clauses.append(f"c.{key} = ${param_idx}")
                    params.append(value)
                    param_idx += 1
                # Time range filters for chunks
                elif key == 'created_at_gte':
                    where_clauses.append(f"c.created_at >= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key == 'created_at_lte':
                    where_clauses.append(f"c.created_at <= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                # Time range filters for document metadata (news articles)
                elif key == 'published_at_gte':
                    where_clauses.append(
                        f"(d.metadata->>'published_date')::timestamptz >= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                elif key == 'published_at_lte':
                    where_clauses.append(
                        f"(d.metadata->>'published_date')::timestamptz <= ${param_idx}")
                    params.append(value)
                    param_idx += 1
                else:
                    logger.warning(
                        f"Unknown filter key in FTS: {key}, ignoring")

        where_sql = " AND ".join(where_clauses)

        fts_query = f"""
            SELECT 
                c.id,
                c.document_id,
                c.text,
                c.metadata,
                c.page_number,
                c.chunk_index,
                d.title,
                d.external_id,
                ts_rank(to_tsvector('simple', c.text), plainto_tsquery('simple', $1)) as fts_score
            FROM fin_ed.chunks c
            JOIN fin_ed.documents d ON c.document_id = d.id
            WHERE {where_sql}
            ORDER BY fts_score DESC
            LIMIT $2
        """

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(fts_query, *params)

        results = []
        for row in rows:
            score = float(row['fts_score'])
            results.append({
                'id': row['id'],
                'document_id': row['document_id'],
                'text': row['text'],
                'metadata': row['metadata'],
                'page_number': row['page_number'],
                'chunk_index': row['chunk_index'],
                'title': row['title'],
                'external_id': row['external_id'],
                'score': score,
                'fts_score': score,  # For HybridRetriever.get_retrieval_stats
            })

        logger.info(
            f"FTS search returned {len(results)} results (filters: {filters})")
        return results

    async def get_chunk_by_id(self, chunk_id: int) -> Optional[Dict]:
        """
        Retrieve single chunk by ID.

        Args:
            chunk_id: Chunk primary key

        Returns:
            Dict with chunk data or None if not found
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT 
                    c.id,
                    c.document_id,
                    c.text,
                    c.metadata,
                    c.page_number,
                    c.chunk_index,
                    c.created_at,
                    d.title,
                    d.external_id
                FROM fin_ed.chunks c
                JOIN fin_ed.documents d ON c.document_id = d.id
                WHERE c.id = $1
            """, chunk_id)

        if not row:
            return None

        return {
            'id': row['id'],
            'document_id': row['document_id'],
            'text': row['text'],
            'metadata': row['metadata'],
            'page_number': row['page_number'],
            'chunk_index': row['chunk_index'],
            'created_at': row['created_at'],
            'title': row['title'],
            'external_id': row['external_id']
        }

    async def get_document_stats(self) -> Dict:
        """
        Get overall document statistics.

        Returns:
            Dict with total_documents, total_chunks, avg_chunks_per_doc, avg_chunk_length
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            stats = await conn.fetchrow("""
                SELECT 
                    COUNT(DISTINCT d.id) as total_documents,
                    COUNT(c.id) as total_chunks,
                    COALESCE(AVG(LENGTH(c.text)), 0) as avg_chunk_length
                FROM fin_ed.documents d
                LEFT JOIN fin_ed.chunks c ON d.id = c.document_id
            """)

            avg_chunks = 0
            if stats['total_documents'] > 0:
                avg_chunks = stats['total_chunks'] / stats['total_documents']

        return {
            'total_documents': stats['total_documents'],
            'total_chunks': stats['total_chunks'],
            'avg_chunks_per_doc': round(avg_chunks, 2),
            'avg_chunk_length': round(float(stats['avg_chunk_length']), 2)
        }

    async def delete_document(self, doc_id: int):
        """
        Delete document and cascade delete all chunks.

        Args:
            doc_id: Document ID to delete
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            # Get document info before deletion
            doc = await conn.fetchrow("""
                SELECT title, external_id FROM fin_ed.documents WHERE id = $1
            """, doc_id)

            if not doc:
                logger.warning(f"Document {doc_id} not found")
                return

            # Delete (cascades to chunks)
            await conn.execute("""
                DELETE FROM fin_ed.documents WHERE id = $1
            """, doc_id)

            logger.info(f"✅ Deleted document {doc_id}: {doc['title']}")

    async def build_vector_index(self):
        """
        Build or rebuild vector index for performance.
        Call after bulk inserts.
        """
        await self.connect()

        async with self.pool.acquire() as conn:
            # Get chunk count
            count_row = await conn.fetchrow("SELECT COUNT(*) as cnt FROM fin_ed.chunks")
            count = count_row['cnt']

            if count == 0:
                logger.info("No chunks to index")
                return

            # Drop existing index if present
            await conn.execute("DROP INDEX IF EXISTS idx_chunks_embedding_ivfflat")

            # Calculate lists parameter (recommended: rows/1000)
            lists = max(10, count // 1000)

            # Create IVFFlat index for cosine distance
            await conn.execute(f"""
                CREATE INDEX idx_chunks_embedding_ivfflat 
                ON fin_ed.chunks 
                USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = {lists})
            """)

            # Analyze for query optimizer
            await conn.execute("ANALYZE fin_ed.chunks")

            logger.info(
                f"✅ Built vector index for {count} chunks (lists={lists})")
