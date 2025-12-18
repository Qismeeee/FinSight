import asyncio
import json
from pathlib import Path
from typing import List, Dict
from sqlalchemy.orm import Session
from sentence_transformers import SentenceTransformer
import numpy as np

from app.core.database import SessionLocal, engine
from app.models.vector_models import Document, DocumentEmbedding, Base
from app.core.config import settings

class ProductionVectorStore:
    """Production-ready PostgreSQL vector store"""
    
    def __init__(self):
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        self.chunk_size = settings.chunk_size
        self.chunk_overlap = settings.chunk_overlap
        
    async def initialize(self):
        """Initialize database tables"""
        Base.metadata.create_all(bind=engine)
        
    def _chunk_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks"""
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), self.chunk_size - self.chunk_overlap):
            chunk = ' '.join(words[i:i + self.chunk_size])
            if chunk.strip():
                chunks.append(chunk)
                
        return chunks
    
    async def ingest_document(self, title: str, content: str, metadata: Dict = None) -> str:
        """Ingest a document with embeddings"""
        db = SessionLocal()
        try:
            # Create document record
            doc = Document(
                title=title,
                content=content,
                metadata=metadata or {}
            )
            db.add(doc)
            db.flush()  # Get the ID
            
            # Split into chunks
            chunks = self._chunk_text(content)
            
            # Generate embeddings for each chunk
            embeddings = self.embedding_model.encode(
                chunks, 
                batch_size=32,
                normalize_embeddings=True
            )
            
            # Store embeddings
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                doc_embedding = DocumentEmbedding(
                    document_id=doc.id,
                    chunk_index=i,
                    chunk_text=chunk,
                    embedding=embedding.tolist()
                )
                db.add(doc_embedding)
            
            db.commit()
            return str(doc.id)
            
        finally:
            db.close()
    
    async def search_similar(self, query: str, limit: int = 5) -> List[Dict]:
        """Search for similar documents using vector similarity"""
        db = SessionLocal()
        try:
            # Generate query embedding
            query_embedding = self.embedding_model.encode([query], normalize_embeddings=True)[0]
            
            # Perform vector search using pgvector
            result = db.execute("""
                SELECT 
                    d.id,
                    d.title,
                    d.content,
                    d.metadata,
                    de.chunk_text,
                    1 - (de.embedding <=> :query_vector::vector) as similarity_score
                FROM document_embeddings de
                JOIN documents d ON de.document_id = d.id
                ORDER BY de.embedding <=> :query_vector::vector
                LIMIT :limit
            """, {
                'query_vector': query_embedding.tolist(),
                'limit': limit
            })
            
            return [dict(row) for row in result.fetchall()]
            
        finally:
            db.close()

# Sample financial documents for ingestion
SAMPLE_DOCUMENTS = [
    {
        "title": "Understanding 401(k) Retirement Plans",
        "content": """
        A 401(k) is a retirement savings plan sponsored by an employer. It allows workers to save and invest a piece of their paycheck before taxes are taken out. Taxes aren't paid until the money is withdrawn from the account. Many employers offer a matching contribution up to a certain percentage of the employee's salary. This free money is essentially an instant return on your investment. 401(k) plans offer several investment options, typically mutual funds that include stocks, bonds, and money market investments. The contribution limit for 2024 is $23,000 for workers under 50, and $30,500 for those 50 and older.
        """,
        "category": "retirement"
    },
    {
        "title": "Investment Diversification Strategies",
        "content": """
        Diversification is a risk management technique that mixes a wide variety of investments within a portfolio. The rationale behind this technique is that a portfolio constructed of different kinds of investments will, on average, yield higher returns and pose a lower risk than any individual investment found within the portfolio. Diversification strives to smooth out unsystematic risk events in a portfolio so the positive performance of some investments neutralizes the negative performance of others. Therefore, the benefits of diversification hold only if the securities in the portfolio are not perfectly correlated. Studies and mathematical models have shown that maintaining a well-diversified portfolio of 25 to 30 stocks yields the most cost-effective level of risk reduction.
        """,
        "category": "investing"
    },
    {
        "title": "Compound Interest Explained",
        "content": """
        Compound interest is the addition of interest to the principal sum of a loan or deposit, or in other words, interest on interest. It is the result of reinvesting interest, rather than paying it out, so that interest in the next period is then earned on the principal sum plus previously accumulated interest. Compound interest is standard in finance and economics. The formula for calculating compound interest is A = P(1 + r/n)^(nt), where A is the final amount, P is the principal, r is the annual interest rate, n is the number of times interest is compounded per year, and t is the number of years. The power of compound interest is often called the "eighth wonder of the world" because of its ability to grow wealth exponentially over time.
        """,
        "category": "basics"
    },
    {
        "title": "Stocks vs Bonds: Key Differences",
        "content": """
        Stocks represent ownership in a company and constitute a claim on part of the company's assets and earnings. When you buy a stock, you're buying a small piece of ownership in the company. Stocks have the potential for higher returns but also come with higher risk. Their value can fluctuate dramatically based on company performance and market conditions.

        Bonds are debt instruments where an investor loans money to an entity (corporate or governmental) which borrows the funds for a defined period of time at a variable or fixed interest rate. Bonds are generally considered safer than stocks but offer lower potential returns. When you buy a bond, you're essentially lending money to the issuer in exchange for regular interest payments and the return of the principal amount at maturity.

        A balanced portfolio typically includes both stocks for growth potential and bonds for stability and income generation.
        """,
        "category": "investing"
    },
    {
        "title": "Tax Loss Harvesting Strategy",
        "content": """
        Tax loss harvesting is the practice of selling an investment at a loss to offset capital gains tax liabilities. This strategy allows investors to reduce their overall tax burden by using investment losses to offset gains from other investments. For example, if you sold Stock A for a $10,000 profit and Stock B for a $10,000 loss, you could use the loss from Stock B to offset the gains from Stock A, resulting in zero capital gains tax.

        The wash sale rule prevents investors from selling a security at a loss and repurchasing the same or substantially identical security within 30 days before or after the sale. Violating this rule means the loss cannot be claimed for tax purposes. To maintain portfolio allocation while respecting the wash sale rule, investors can purchase a similar but not substantially identical investment, such as a different fund tracking the same index or a similar company in the same sector.
        """,
        "category": "taxes"
    }
]

async def ingest_sample_documents():
    """Ingest sample financial documents"""
    vector_store = ProductionVectorStore()
    await vector_store.initialize()
    
    for doc in SAMPLE_DOCUMENTS:
        doc_id = await vector_store.ingest_document(
            title=doc["title"],
            content=doc["content"],
            metadata={"category": doc["category"]}
        )
        print(f"Ingested document: {doc['title']} (ID: {doc_id})")
    
    print(f"\nSuccessfully ingested {len(SAMPLE_DOCUMENTS)} financial documents")

if __name__ == "__main__":
    asyncio.run(ingest_sample_documents())