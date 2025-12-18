from pathlib import Path
from typing import List
import time

from llama_index.core import SimpleDirectoryReader, VectorStoreIndex
from llama_index.core import Document as LlamaDocument
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core import StorageContext
from llama_index.vector_stores.postgres import PGVectorStore
from llama_index.storage.kvstore.postgres import PostgresKVStore
from llama_index.storage.docstore.postgres import PostgresDocumentStore
from llama_index.storage.index_store.postgres import PostgresIndexStore

from app.agents.parser.custom_parsing import FallbackPDFReader
from app.core.config.gemma_embedder_optimized import OptimizedGemmaEmbedder
from app.utils import write_log

logger = write_log.setup_logger(__name__)

class FastIndexBuilder:
    """Simple, fast index builder - no semantic complexity"""
    
    def __init__(self, engine, docs_path: str, embed_dim: int = 768, **pg_config):
        self.engine = engine
        self.docs_path = Path(docs_path)
        self.embed_dim = embed_dim
        self.pg_config = pg_config
        
        # Simple sentence splitter - fast and effective
        self.splitter = SentenceSplitter(
            chunk_size=1024,
            chunk_overlap=128,
            paragraph_separator="\n\n",
            secondary_chunking_regex="[.!?]+",
        )
        
        # Optimized embedder
        self.embed_model = OptimizedGemmaEmbedder()
    
    def build(self, overwrite: bool = False) -> VectorStoreIndex:
        """Build index fast"""
        start_time = time.time()
        
        # 1. Setup infrastructure
        self._setup_postgres(overwrite)
        
        # 2. Load documents
        logger.info(f"Loading documents from {self.docs_path}")
        reader = SimpleDirectoryReader(
            input_dir=str(self.docs_path),
            file_extractor={".pdf": FallbackPDFReader()},
            recursive=True
        )
        documents = reader.load_data()
        logger.info(f"Loaded {len(documents)} documents")
        
        # 3. Simple chunking
        logger.info("Creating chunks...")
        nodes = self.splitter.get_nodes_from_documents(documents)
        logger.info(f"Created {len(nodes)} chunks")
        
        # 4. Create storage context
        storage_context = self._create_storage_context()
        
        # 5. Build index
        logger.info("Building vector index...")
        index = VectorStoreIndex(
            nodes,
            storage_context=storage_context,
            embed_model=self.embed_model,
            show_progress=True
        )
        
        # 6. Create optimized indexes
        self._create_db_indexes()
        
        total_time = time.time() - start_time
        logger.info(f"Index built in {total_time:.1f}s ({len(nodes)} chunks)")
        
        return index
    
    def _setup_postgres(self, overwrite: bool):
        """Setup PostgreSQL tables"""
        from sqlalchemy import text
        
        with self.engine.begin() as conn:
            # Ensure extensions
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            
            if overwrite:
                # Clean tables
                conn.execute(text(f'DROP TABLE IF EXISTS "{self.pg_config["pg_schema"]}"."{self.pg_config["pg_collection"]}" CASCADE'))
                conn.execute(text(f'DELETE FROM "{self.pg_config["pg_schema"]}"."data_kvstore" WHERE namespace LIKE %s OR namespace LIKE %s'), 
                           (f"%{self.pg_config['docstore_ns']}%", f"%{self.pg_config['index_ns']}%"))
        
        logger.info("PostgreSQL setup complete")
    
    def _create_storage_context(self) -> StorageContext:
        """Create optimized storage context"""
        url = self.engine.url
        
        vector_store = PGVectorStore.from_params(
            database=url.database,
            host=url.host,
            port=url.port or 5432,
            user=url.username,
            password=url.password,
            table_name=self.pg_config["pg_collection"],
            embed_dim=self.embed_dim,
            schema_name=self.pg_config["pg_schema"]
        )
        
        kvstore = PostgresKVStore.from_params(
            database=url.database,
            host=url.host,
            port=url.port or 5432,
            user=url.username,
            password=url.password,
            schema_name=self.pg_config["pg_schema"]
        )
        
        return StorageContext.from_defaults(
            vector_store=vector_store,
            docstore=PostgresDocumentStore(postgres_kvstore=kvstore, namespace=self.pg_config["docstore_ns"]),
            index_store=PostgresIndexStore(postgres_kvstore=kvstore, namespace=self.pg_config["index_ns"])
        )
    
    def _create_db_indexes(self):
        """Create optimized database indexes"""
        from sqlalchemy import text
        
        schema = self.pg_config["pg_schema"]
        table = self.pg_config["pg_collection"]
        
        with self.engine.begin() as conn:
            # HNSW index for fast similarity search
            conn.execute(text(f'''
                CREATE INDEX IF NOT EXISTS {table}_embedding_hnsw_idx 
                ON "{schema}"."{table}" 
                USING hnsw (embedding vector_cosine_ops)
                WITH (m = 16, ef_construction = 64)
            '''))
            
            # Regular indexes for filtering
            conn.execute(text(f'''
                CREATE INDEX IF NOT EXISTS {table}_metadata_gin_idx 
                ON "{schema}"."{table}" 
                USING gin (metadata)
            '''))
        
        logger.info("Database indexes created")