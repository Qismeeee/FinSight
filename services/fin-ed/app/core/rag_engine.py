import logging
import asyncio
import time
import uuid
import json
from typing import List, Dict, Any, Optional, AsyncGenerator
from datetime import datetime
from pathlib import Path
from fastapi import HTTPException

from app.core.vector_store_simple import SimpleVectorStore
from app.core.document_processor_simple import SimpleDocumentProcessor
from app.core.retriever_simple import SimpleRetriever
from app.core.config import settings
from app.core.llm.client import llm_client
from app.core.llm.prompts import (
    build_rag_prompt, 
    NO_CONTEXT_MESSAGE_VI,
    FALLBACK_MESSAGE_VI
)
from app.schemas.education import EducationQuery, EducationResponse, Citation

logger = logging.getLogger(__name__)

class RAGEngine:
    """
    Production-ready RAG pipeline for financial education.
    
    Architecture: Vector store + Cross-encoder reranking + LLM generation
    Technique: Orion-based retrieval with streaming response generation
    
    Pipeline:
    1. Document ingestion (PDF -> chunks -> embeddings)
    2. Semantic retrieval (vector similarity)
    3. Cross-encoder reranking (relevance scoring)
    4. Context-aware response generation
    5. Real-time streaming delivery
    """
    
    def __init__(self):
        self.vector_store = SimpleVectorStore()
        self.document_processor = SimpleDocumentProcessor()
        self.retriever = None
        self.is_initialized = False
        
    async def initialize(self):
        """Initialize all RAG components"""
        try:
            start_time = time.time()
            
            # Initialize vector store
            logger.info("Initializing vector store...")
            await self.vector_store.initialize()
            
            # Initialize retriever with vector store
            logger.info("Initializing hybrid retriever...")
            self.retriever = SimpleRetriever(self.vector_store)
            await self.retriever.initialize()
            
            self.is_initialized = True
            init_time = time.time() - start_time
            
            logger.info(f"RAG engine initialized successfully in {init_time:.2f}s")
            
        except Exception as e:
            logger.error(f"Failed to initialize RAG engine: {e}")
            raise
    
    async def ingest_documents(
        self, 
        file_paths: List[str],
        batch_size: int = 50
    ) -> Dict[str, Any]:
        """
        Ingest PDF documents into vector store.
        
        Technique: Batch processing with semantic chunking
        Returns: Ingestion statistics
        """
        if not self.is_initialized:
            raise RuntimeError("RAG engine not initialized")
        
        try:
            start_time = time.time()
            all_documents = []
            processing_stats = []
            
            # Process each file
            for file_path in file_paths:
                logger.info(f"Processing {Path(file_path).name}...")
                
                file_start = time.time()
                documents = self.document_processor.process_document(file_path)
                file_time = time.time() - file_start
                
                all_documents.extend(documents)
                
                # Collect processing stats
                file_stats = {
                    "file_name": Path(file_path).name,
                    "chunks_created": len(documents),
                    "processing_time": file_time
                }
                processing_stats.append(file_stats)
            
            if not all_documents:
                logger.warning("No documents to ingest")
                return {"status": "no_documents", "total_chunks": 0}
            
            # Batch ingestion into vector store
            logger.info(f"Ingesting {len(all_documents)} chunks into vector store...")
            
            ingested_count = 0
            for i in range(0, len(all_documents), batch_size):
                batch = all_documents[i:i + batch_size]
                doc_ids = await self.vector_store.add_documents(batch)
                ingested_count += len(doc_ids)
                
                logger.info(f"Ingested batch {i//batch_size + 1}: {len(doc_ids)} documents")
            
            total_time = time.time() - start_time
            
            # Generate comprehensive stats
            stats = {
                "status": "success",
                "total_files": len(file_paths),
                "total_chunks": ingested_count,
                "ingestion_time": total_time,
                "throughput_chunks_per_sec": ingested_count / total_time,
                "file_stats": processing_stats,
                "vector_store_stats": self.vector_store.get_stats()
            }
            
            logger.info(f"Ingestion complete: {ingested_count} chunks in {total_time:.2f}s")
            return stats
            
        except Exception as e:
            logger.error(f"Error during document ingestion: {e}")
            return {"status": "error", "error": str(e)}

    async def query(self, query: EducationQuery) -> EducationResponse:
        """Process a question and return a comprehensive answer with citations"""
        try:
            start_time = datetime.utcnow()
            
            if not self.is_initialized:
                raise RuntimeError("RAG engine not initialized")
            
            # Execute RAG query pipeline
            rag_results = await self._execute_rag_query(
                query.question,
                k=5,
                use_reranking=True
            )
            
            model_used = "none"
            retrieval_stats = {}
            
            if not rag_results.get("results"):
                answer = NO_CONTEXT_MESSAGE_VI
                confidence_score = 0.1
                citations = []
            else:
                # Calculate confidence based on retrieval stats
                stats = rag_results.get("stats", {})
                avg_score = stats.get("avg_score", 0.5)
                confidence_score = min(0.95, max(settings.RAG_CONFIDENCE_LOW, avg_score))
                
                # Determine query complexity based on configurable threshold
                complexity = "high" if len(query.question) > settings.RAG_COMPLEXITY_THRESHOLD or "?" in query.question[:-1] else "normal"
                
                # Build LLM prompts using system prompts
                system_prompt, user_prompt = build_rag_prompt(
                    question=query.question,
                    context=rag_results["context"],
                    confidence=confidence_score,
                    complexity=complexity
                )
                
                # Generate answer using LLM with proper system prompts
                messages = llm_client.build_messages(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt
                )
                
                llm_response = await llm_client.generate(
                    messages=messages,
                    confidence=confidence_score,
                    complexity=complexity,
                    stream=False
                )
                
                if llm_response.success:
                    answer = llm_response.answer
                    model_used = llm_response.model_used
                    logger.info(
                        f"LLM response generated: model={llm_response.model_used}, "
                        f"tokens={llm_response.tokens_used}, latency={llm_response.latency_ms:.0f}ms"
                    )
                else:
                    answer = FALLBACK_MESSAGE_VI
                    logger.warning(f"LLM generation failed: {llm_response.error}")
                
                retrieval_stats = stats
                
                # Create citations from results
                citations = []
                for result in rag_results["results"]:
                    # Clamp score to valid range [0, 1]
                    raw_score = result.get("score", 0.0)
                    clamped_score = max(0.0, min(1.0, raw_score))
                    
                    citation = Citation(
                        id=str(uuid.uuid4()),
                        title=result.get("source", "Tài liệu giáo dục tài chính"),
                        content=result.get("content", "")[:500] if result.get("content") else "",
                        page=result.get("page"),
                        score=round(clamped_score, 3),
                        author="Financial Education Document",
                        source=result.get("source", "Unknown")
                    )
                    citations.append(citation)
            
            # Generate related topics
            related_topics = self._generate_related_topics(query.question)
            
            end_time = datetime.utcnow()
            response_time = max(1, int((end_time - start_time).total_seconds() * 1000))
            
            return EducationResponse(
                answer=answer,
                citations=citations,
                confidence_score=round(confidence_score, 3),
                related_topics=related_topics,
                session_id=query.session_id or str(uuid.uuid4()),
                response_time_ms=response_time,
                model_used=model_used,
                retrieval_stats=retrieval_stats
            )
            
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            raise HTTPException(status_code=500, detail="Internal server error")
    
    async def _execute_rag_query(
        self,
        question: str,
        k: int = 5,
        use_reranking: bool = True
    ) -> Dict[str, Any]:
        """Execute RAG retrieval pipeline"""
        try:
            # Retrieve relevant documents using hybrid retriever
            results = self.retriever.retrieve(
                query=question,
                k=k,
                use_reranking=use_reranking
            )
            
            if not results:
                return {"results": [], "context": "", "stats": {}}
            
            # Format results and build context
            formatted_results = []
            context_parts = []
            
            for doc_dict, score in results:
                content = doc_dict.get("page_content", "")
                metadata = doc_dict.get("metadata", {})
                
                formatted_result = {
                    "content": content,
                    "score": score,
                    "source": metadata.get("file_name", "Unknown"),
                    "page": metadata.get("page_number"),
                    "topics": metadata.get("financial_topics", [])
                }
                formatted_results.append(formatted_result)
                
                # Add to context with source attribution
                source_info = f"[{metadata.get('file_name', 'Unknown')}]"
                context_parts.append(f"{source_info} {content}")
            
            # Get retrieval statistics
            stats = self.retriever.get_retrieval_stats(results)
            
            return {
                "results": formatted_results,
                "context": "\n\n".join(context_parts),
                "stats": stats
            }
            
        except Exception as e:
            logger.error(f"Error in RAG query execution: {e}")
            return {"results": [], "context": "", "stats": {}}
    
    def _build_answer_from_context(self, question: str, context: str) -> str:
        """Build comprehensive answer from retrieved context"""
        if not context.strip():
            return "I don't have specific information about that topic in my knowledge base."
        
        # Extract key points from context
        context_snippet = context[:500] + "..." if len(context) > 500 else context
        
        # Generate contextual response
        answer = f"""Based on the financial education materials in my knowledge base:

{context_snippet}

This information directly addresses your question about {question.lower()}. The answer is sourced from reputable financial education documents to ensure accuracy and reliability."""
        
        return answer
    
    
    def _generate_related_topics(self, question: str) -> List[str]:
        """Generate related topics based on the question - Vietnamese context"""
        topics_map = {
            # Vietnamese keywords
            "tiết kiệm": ["Quỹ dự phòng khẩn cấp", "Lãi suất tiết kiệm ngân hàng", "Mục tiêu tài chính"],
            "đầu tư": ["Đa dạng hóa danh mục", "Quản lý rủi ro đầu tư", "Cổ phiếu và trái phiếu"],
            "ngân sách": ["Theo dõi chi tiêu", "Phương pháp 50/30/20", "Kiểm soát chi tiêu"],
            "thẻ tín dụng": ["Điểm tín dụng", "Phí và lãi suất thẻ", "Thanh toán thẻ đúng hạn"],
            "vay": ["Lãi suất vay tiêu dùng", "So sánh khoản vay", "Trả nợ hiệu quả"],
            "thuế": ["Thuế thu nhập cá nhân", "Giảm trừ thuế", "Khai báo thuế"],
            "bảo hiểm": ["Bảo hiểm nhân thọ", "Bảo hiểm y tế", "Bảo hiểm tài sản"],
            "hưu trí": ["Quỹ hưu trí tự nguyện", "BHXH", "Lập kế hoạch hưu trí"],
            "chi tiêu": ["Theo dõi chi tiêu hàng ngày", "Giảm chi phí không cần thiết", "Ưu tiên chi tiêu"],
            # English keywords  
            "visa": ["Thẻ Visa Debit", "Thẻ Visa Credit", "Thanh toán quốc tế"],
            "mastercard": ["Thẻ Mastercard", "Giao dịch trực tuyến", "Bảo mật thanh toán"],
            "credit": ["Điểm tín dụng", "Hạn mức tín dụng", "Lịch sử tín dụng"],
            "invest": ["Đầu tư chứng khoán", "Quỹ đầu tư", "Bất động sản"],
            "budget": ["Lập ngân sách cá nhân", "Quản lý dòng tiền", "Tiết kiệm hàng tháng"],
            "save": ["Tiết kiệm tự động", "Lãi kép", "Mục tiêu tiết kiệm"],
        }
        
        question_lower = question.lower()
        related = []
        
        for keyword, topics in topics_map.items():
            if keyword in question_lower:
                related.extend(topics[:2])
        
        return related[:4] if related else ["Quản lý tài chính cá nhân", "Lập kế hoạch tài chính"]
    
    async def stream_query(self, query: EducationQuery) -> AsyncGenerator[str, None]:
        """Stream response for real-time user experience using LLM streaming"""
        try:
            if not self.is_initialized:
                raise RuntimeError("RAG engine not initialized")
            
            # Execute RAG retrieval
            rag_results = await self._execute_rag_query(
                query.question,
                k=5,
                use_reranking=True
            )
            
            if not rag_results.get("results"):
                yield f"data: {json.dumps({'content': NO_CONTEXT_MESSAGE_VI})}\n\n"
                yield f"data: {json.dumps({'done': True})}\n\n"
                return
            
            # Calculate confidence and complexity
            stats = rag_results.get("stats", {})
            confidence = min(0.95, max(0.3, stats.get("avg_score", 0.5)))
            complexity = "high" if len(query.question) > 100 else "normal"
            
            # Build prompts
            system_prompt, user_prompt = build_rag_prompt(
                question=query.question,
                context=rag_results["context"],
                confidence=confidence,
                complexity=complexity
            )
            
            messages = llm_client.build_messages(
                system_prompt=system_prompt,
                user_prompt=user_prompt
            )
            
            # Stream from LLM
            stream_generator = await llm_client.generate(
                messages=messages,
                confidence=confidence,
                complexity=complexity,
                stream=True
            )
            
            async for chunk in stream_generator:
                yield f"data: {json.dumps({'content': chunk})}\n\n"
            
            yield f"data: {json.dumps({'done': True})}\n\n"
            
        except Exception as e:
            logger.error(f"Error in stream query: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    async def get_engine_stats(self) -> Dict[str, Any]:
        """Get comprehensive RAG engine statistics"""
        if not self.is_initialized:
            return {"status": "not_initialized"}
        
        return {
            "status": "initialized",
            "vector_store": self.vector_store.get_stats(),
            "components": {
                "vector_store": "ChromaDB + FAISS hybrid",
                "document_processor": "PyMuPDF with semantic chunking", 
                "retriever": "Cross-encoder reranking (MS-MARCO)",
                "embedding_model": settings.embedding_model
            },
            "performance_targets": {
                "retrieval_latency_ms": "< 500",
                "end_to_end_response_s": "< 2",
                "relevance_score": "> 0.8 (NDCG@5)",
                "context_coverage": "85% answer accuracy"
            }
        }

    async def health_check(self) -> Dict[str, Any]:
        """Health check for RAG engine components"""
        try:
            health = {
                "status": "healthy" if self.is_initialized else "not_initialized",
                "timestamp": time.time(),
                "components": {}
            }
            
            if self.is_initialized:
                # Check vector store
                vs_stats = self.vector_store.get_stats()
                health["components"]["vector_store"] = {
                    "status": "healthy",
                    "documents": vs_stats.get("total_documents", 0)
                }
                
                # Check retriever
                health["components"]["retriever"] = {
                    "status": "healthy" if self.retriever else "not_initialized",
                    "reranker_loaded": bool(self.retriever and self.retriever.reranker.model)
                }
            
            return health
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": time.time()
            }

# Global RAG engine instance
rag_engine = RAGEngine()