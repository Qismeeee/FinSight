import asyncio
import os
from sqlalchemy import create_engine, text, Column, String, DateTime, JSON
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from pgvector.sqlalchemy import Vector
import uuid
from datetime import datetime

Base = declarative_base()

class FinancialDocument(Base):
    __tablename__ = "financial_documents"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    file_name = Column(String, nullable=False)
    page_number = Column(String)
    content = Column(String, nullable=False)
    embedding = Column(Vector(384), nullable=False)
    doc_metadata = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)

class ChatSession(Base):
    __tablename__ = "chat_sessions"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=False)
    query = Column(String, nullable=False)
    response = Column(String, nullable=False)
    sources = Column(JSON, default=[])
    created_at = Column(DateTime, default=datetime.utcnow)

class DatabaseManager:
    """Simple database manager for A+ performance"""
    
    def __init__(self, database_url: str):
        self.engine = create_async_engine(database_url)
        self.async_session = async_sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )
    
    async def init_db(self):
        """Initialize database tables"""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            
        # Build vector index if documents exist
        await self._build_vector_index()
    
    async def _build_vector_index(self):
        """Build vector index for optimal performance"""
        async with self.async_session() as session:
            # Check if we have documents
            result = await session.execute(text("SELECT COUNT(*) FROM financial_documents"))
            count = result.scalar()
            
            if count > 0:
                await session.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_docs_embedding 
                    ON financial_documents 
                    USING ivfflat (embedding vector_cosine_ops) 
                    WITH (lists = max(1, %s / 1000))
                """, count))
                
                await session.execute(text("ANALYZE financial_documents"))
                await session.commit()
                print(f"✅ Built vector index for {count} documents")
    
    async def insert_documents(self, documents: list):
        """Batch insert documents for optimal performance"""
        async with self.async_session() as session:
            session.add_all(documents)
            await session.commit()
            print(f"✅ Inserted {len(documents)} documents")
        
        # Rebuild index if significant documents added
        if len(documents) > 100:
            await self._build_vector_index()
    
    async def search_similar(self, query_embedding: list, limit: int = 5):
        """Vector search with optimal performance"""
        async with self.async_session() as session:
            result = await session.execute(text("""
                SELECT id, content, metadata, file_name,
                       1 - (embedding <=> :query::vector) as similarity
                FROM financial_documents
                ORDER BY embedding <=> :query::vector
                LIMIT :limit
            """), {
                "query": query_embedding,
                "limit": limit
            })
            
            return result.fetchall()
    
    async def save_chat_session(self, user_id: str, query: str, response: str, sources: list):
        """Save chat session for context"""
        async with self.async_session() as session:
            session.add(ChatSession(
                user_id=user_id,
                query=query,
                response=response,
                sources=sources
            ))
            await session.commit()
    
    async def get_user_context(self, user_id: str, limit: int = 10):
        """Get recent chat context for user"""
        async with self.async_session() as session:
            result = await session.execute(text("""
                SELECT query, response, created_at
                FROM chat_sessions
                WHERE user_id = :user_id
                ORDER BY created_at DESC
                LIMIT :limit
            """), {"user_id": user_id, "limit": limit})
            
            return result.fetchall()

# Global instance
db_manager = None

async def get_db():
    """Get database manager instance"""
    global db_manager
    if not db_manager:
        database_url = os.getenv("DATABASE_URL", "postgresql+asyncpg://finsight:finsight123@postgres:5432/finsight")
        db_manager = DatabaseManager(database_url)
        await db_manager.init_db()
    return db_manager