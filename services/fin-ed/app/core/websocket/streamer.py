"""
WebSocket streaming helper for RAG query responses.
Handles real-time streaming of retrieval results and LLM responses.
"""

import logging
import json
import time
import asyncio
from typing import Dict, Any
from fastapi import WebSocket, WebSocketDisconnect

from app.schemas.education import EducationQuery
from app.core.rag_engine import RAGEngine

logger = logging.getLogger(__name__)


class WebSocketStreamer:
    """WebSocket streamer for RAG responses with real-time updates"""
    
    @staticmethod
    async def stream_rag_response(
        ws: WebSocket,
        query: EducationQuery,
        rag_engine: RAGEngine
    ) -> None:
        """
        Stream RAG response through WebSocket.
        
        Protocol:
        1. Send retrieval status
        2. Stream LLM response chunks
        3. Send final message with citations
        4. Handle errors gracefully
        
        Args:
            ws: WebSocket connection
            query: Education query
            rag_engine: RAG engine instance
        """
        start_time = time.time()
        
        try:
            # Phase 1: Retrieval
            await ws.send_json({
                "type": "status",
                "message": "Retrieving relevant documents..."
            })
            
            # Execute RAG query
            rag_results = await rag_engine._execute_rag_query(
                query.question,
                k=5,
                use_reranking=True
            )
            
            # Send retrieval results
            results_count = len(rag_results.get("results", []))
            avg_confidence = rag_results.get("stats", {}).get("avg_score", 0.0)
            
            await ws.send_json({
                "type": "retrieval",
                "results_count": results_count,
                "confidence": round(avg_confidence, 3)
            })
            
            # Phase 2: Generate answer
            if not rag_results.get("results"):
                # No results found
                await ws.send_json({
                    "type": "final",
                    "answer": "I don't have specific information about that topic in my knowledge base. For personalized financial advice, please consult with a qualified financial advisor.",
                    "citations": [],
                    "confidence": 0.1,
                    "response_time_ms": int((time.time() - start_time) * 1000)
                })
                return
            
            # Build answer from context
            context = rag_results["context"]
            answer = rag_engine._build_answer_from_context(query.question, context)
            
            # Stream answer word by word
            await ws.send_json({
                "type": "status",
                "message": "Generating answer..."
            })
            
            words = answer.split(' ')
            for i, word in enumerate(words):
                await ws.send_json({
                    "type": "chunk",
                    "delta": word + ' ',
                    "progress": int((i / len(words)) * 100)
                })
                # Small delay for streaming effect
                await asyncio.sleep(0.03)
            
            # Phase 3: Send final message with citations
            citations = []
            for result in rag_results["results"]:
                citation = {
                    "id": str(hash(result.get("source", "Unknown"))),
                    "title": result.get("source", "Unknown Source"),
                    "author": "Financial Education Document",
                    "source": result.get("source", "Unknown"),
                    "relevance_score": round(result.get("score", 0.0), 3)
                }
                citations.append(citation)
            
            # Calculate confidence score
            stats = rag_results.get("stats", {})
            confidence_score = min(0.95, max(0.3,
                stats.get("avg_score", 0.5) * len(citations) / 5
            ))
            
            # Generate related topics
            related_topics = rag_engine._generate_related_topics(query.question)
            
            response_time_ms = int((time.time() - start_time) * 1000)
            
            await ws.send_json({
                "type": "final",
                "answer": answer,
                "citations": citations,
                "confidence": round(confidence_score, 3),
                "related_topics": related_topics,
                "response_time_ms": response_time_ms
            })
            
            logger.info(f"WebSocket stream completed in {response_time_ms}ms")
            
        except WebSocketDisconnect:
            logger.info("WebSocket disconnected during streaming")
            raise
            
        except Exception as e:
            logger.error(f"Error during WebSocket streaming: {e}", exc_info=True)
            try:
                await ws.send_json({
                    "type": "error",
                    "message": "An error occurred while processing your query. Please try again.",
                    "error_code": "STREAM_ERROR"
                })
            except:
                pass  # Connection might already be closed
    
    @staticmethod
    async def handle_connection_with_timeout(
        ws: WebSocket,
        timeout_seconds: int = 60
    ):
        """
        Handle WebSocket connection with timeout.
        
        Args:
            ws: WebSocket connection
            timeout_seconds: Maximum connection duration
        """
        try:
            await asyncio.wait_for(
                ws.receive_json(),
                timeout=timeout_seconds
            )
        except asyncio.TimeoutError:
            logger.warning("WebSocket connection timeout")
            await ws.send_json({
                "type": "error",
                "message": "Connection timeout",
                "error_code": "TIMEOUT"
            })
            await ws.close()
