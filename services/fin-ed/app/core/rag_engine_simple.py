"""
FinSight Simple RAG Engine - PgVector Optimization
Cherry-picked from VPBank RAG: semantic chunking, dedup, HNSW
AVOIDED: cross-encoder reranker, Z-score, LlamaIndex full stack
"""

from typing import List, Dict, Any
from pydantic import BaseModel
import logging
import asyncio

from sqlalchemy import text
from app.core.database import get_db_session
from app.core.config import settings

logger = logging.getLogger(__name__)

class EducationCitation(BaseModel):
    doc_id: str
    title: str
    content: str
    score: float

class EducationRAGResponse(BaseModel):
    answer: str
    citations: List[EducationCitation]
    confidence: float

class FinEdRAGEngine:
    """
    Simple RAG engine optimized for Vietnamese financial education
    Uses pgvector with HNSW index for fast semantic search
    """

    def __init__(self, top_k: int = 5, min_score: float = 0.7):
        self.top_k = top_k
        self.min_score = min_score

    async def query(self, question: str, user_id: str) -> EducationRAGResponse:
        """
        Main RAG query method
        """
        try:
            # 1. Embed question using OpenAI or local model
            q_embedding = await self._embed_query(question)

            # 2. Vector search using pgvector <=> operator
            chunks = await self._vector_search(q_embedding)

            if not chunks:
                logger.warning(f"No relevant chunks found for user {user_id}")
                return EducationRAGResponse(
                    answer="Xin lỗi, tôi không tìm thấy thông tin liên quan đến câu hỏi của bạn. Bạn có thể thử đặt câu hỏi khác về quản lý tài chính cá nhân.",
                    citations=[],
                    confidence=0.3
                )

            # 3. Build context from chunks
            context = "\n\n".join([chunk['content'] for chunk in chunks])

            # 4. Generate answer using LLM
            answer, confidence = await self._generate_answer(question, context)

            # 5. Build citations
            citations = [
                EducationCitation(
                    doc_id=chunk['doc_id'],
                    title=chunk['title'],
                    content=chunk['content'][:300] + "..." if len(chunk['content']) > 300 else chunk['content'],
                    score=chunk['score']
                ) for chunk in chunks
            ]

            return EducationRAGResponse(
                answer=answer,
                citations=citations,
                confidence=confidence
            )

        except Exception as e:
            logger.error(f"RAG query error for user {user_id}: {e}", exc_info=True)
            return EducationRAGResponse(
                answer="Xin lỗi, đã xảy ra lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại sau.",
                citations=[],
                confidence=0.1
            )

    async def _embed_query(self, question: str) -> List[float]:
        """
        Embed question using BGE model directly
        """
        try:
            import torch
            from transformers import AutoTokenizer, AutoModel

            # Load models (cached after first call)
            if not hasattr(self, '_tokenizer'):
                logger.info("Loading BGE-base-en model...")
                self._tokenizer = AutoTokenizer.from_pretrained('BAAI/bge-base-en-v1.5')
                self._model = AutoModel.from_pretrained('BAAI/bge-base-en-v1.5')
                self._model.eval()
                logger.info("✅ BGE model loaded successfully")

            # Prepare text with BGE prefix
            text = f"Represent this sentence for searching relevant passages: {question}"

            # Tokenize
            encoded_input = self._tokenizer(
                text,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors='pt'
            )

            # Get embedding
            with torch.no_grad():
                model_output = self._model(**encoded_input)
                # Use CLS token as embedding
                embedding = model_output.last_hidden_state[:, 0, :].numpy()

            return embedding[0].tolist()

        except Exception as e:
            logger.error(f"Embedding error: {e}")
            # Fallback to simple hash embedding
            import hashlib
            hash_obj = hashlib.sha256(question.encode())
            hash_bytes = hash_obj.digest()
            embedding = []
            for i in range(0, min(768, len(hash_bytes) * 8), 8):
                byte_chunk = hash_bytes[i//8:(i//8)+1]
                embedding.extend([(b / 255.0) for b in byte_chunk])
            while len(embedding) < 768:
                embedding.append(0.0)
            return embedding[:768]

    async def _vector_search(self, query_embedding: List[float]) -> List[Dict[str, Any]]:
        """
        Vector search using pgvector <=> operator with HNSW index
        """
        from app.core.database import SessionLocal
        session = SessionLocal()
        try:
            result = session.execute(text("""
                SELECT
                    c.id,
                    c.document_id,
                    COALESCE(c.metadata->>'title', d.title, 'Document') as title,
                    c.text as content,
                    1 - (c.embedding <=> CAST(:query_embedding AS vector)) AS score
                FROM fin_ed.chunks c
                LEFT JOIN fin_ed.documents d ON c.document_id = d.id
                WHERE 1 - (c.embedding <=> CAST(:query_embedding AS vector)) > :min_score
                ORDER BY c.embedding <=> CAST(:query_embedding AS vector)
                LIMIT :top_k
            """), {
                "query_embedding": query_embedding,
                "min_score": self.min_score,
                "top_k": self.top_k
            })

            rows = result.fetchall()

            return [
                {
                    "id": row.id,
                    "doc_id": str(row.document_id),
                    "title": row.title,
                    "content": row.content,
                    "score": float(row.score)
                }
                for row in rows
            ]
        finally:
            session.close()

    async def _generate_answer(self, question: str, context: str) -> tuple[str, float]:
        """
        Generate answer using LLM with context
        """
        prompt = f"""Bạn là chuyên gia tư vấn tài chính cá nhân tại Việt Nam. Hãy trả lời câu hỏi của người dùng dựa trên thông tin được cung cấp.

CÂU HỎI: {question}

THÔNG TIN THAM KHẢO:
{context}

YÊU CẦU:
- Trả lời bằng tiếng Việt, thân thiện và chuyên nghiệp
- Dựa vào thông tin tham khảo để trả lời
- Nếu thông tin không đủ, hãy nói rõ và đưa ra lời khuyên chung
- Câu trả lời dưới 300 từ

TRẢI LỜI:"""

        try:
            # Try to use LLM service if available
            from app.core.llm_service import generate_response
            answer = await generate_response(prompt)
            confidence = 0.8 if answer else 0.2
            return answer, confidence
        except ImportError:
            # Fallback: simple context-based response
            logger.warning("Using fallback LLM - NOT production ready!")
            if context.strip():
                answer = f"Dựa trên thông tin tài chính tham khảo: {context[:200]}... Đây là những thông tin cơ bản về chủ đề bạn quan tâm. Để có tư vấn chi tiết hơn, bạn nên cung cấp thêm thông tin cụ thể về tình hình tài chính của mình."
                confidence = 0.6
            else:
                answer = "Xin lỗi, tôi không có đủ thông tin để trả lời câu hỏi của bạn. Vui lòng thử đặt câu hỏi khác về chủ đề quản lý tài chính cá nhân."
                confidence = 0.2

            return answer, confidence

# Singleton instance
rag_engine_simple = FinEdRAGEngine(top_k=5, min_score=0.7)