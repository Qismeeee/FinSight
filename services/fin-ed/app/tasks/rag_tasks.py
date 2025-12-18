"""
RAG (Retrieval-Augmented Generation) tasks for Financial Education Service
Handles document processing, embedding generation, and similarity search
"""

import logging
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from celery import current_task
from ..core.celery import celery_app
from ..core.database import get_db
from ..models.vector_models import Document
from ..services.rag_service import RAGService

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="app.tasks.rag_tasks.process_document")
def process_document(self, document_id: str, user_id: str) -> Dict[str, Any]:
    """Process financial education document for RAG indexing"""
    try:
        # Update task status
        self.update_state(
            state="PROCESSING",
            meta={"document_id": document_id, "stage": "Starting document processing"}
        )

        # Get document from database
        with get_db() as db:
            document = db.query(Document).filter(
                Document.id == document_id,
                Document.user_id == user_id
            ).first()

            if not document:
                raise ValueError(f"Document {document_id} not found")

            # Initialize RAG service
            rag_service = RAGService()

            # Process document in chunks
            chunks = rag_service.chunk_document(document.content)

            # Update progress
            self.update_state(
                state="PROCESSING",
                meta={
                    "document_id": document_id,
                    "stage": f"Processing {len(chunks)} chunks"
                }
            )

            # Generate embeddings and store in vector database
            embedded_chunks = []
            for i, chunk in enumerate(chunks):
                # Update progress for each chunk
                progress = (i + 1) / len(chunks) * 80  # 80% of processing
                self.update_state(
                    state="PROCESSING",
                    meta={
                        "document_id": document_id,
                        "stage": f"Processing chunk {i+1}/{len(chunks)}",
                        "progress": progress
                    }
                )

                # Generate embedding
                embedding = rag_service.generate_embedding(chunk)
                embedded_chunks.append({
                    "content": chunk,
                    "embedding": embedding,
                    "metadata": {
                        "document_id": document_id,
                        "user_id": user_id,
                        "chunk_index": i,
                        "processed_at": datetime.utcnow().isoformat()
                    }
                })

            # Store embeddings in vector database
            rag_service.store_embeddings(embedded_chunks)

            # Update document status
            document.processed = True
            document.processed_at = datetime.utcnow()
            document.chunk_count = len(chunks)
            db.commit()

            return {
                "status": "success",
                "document_id": document_id,
                "chunks_processed": len(chunks),
                "processing_time": (datetime.utcnow() - document.created_at).total_seconds()
            }

    except Exception as e:
        logger.error(f"Error processing document {document_id}: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "document_id": document_id}
        )
        raise


@celery_app.task(bind=True, name="app.tasks.rag_tasks.update_embeddings")
def update_embeddings(self) -> Dict[str, Any]:
    """Update embeddings for all documents that need reprocessing"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Finding documents to update"}
        )

        with get_db() as db:
            # Find documents that need updating
            documents_to_update = db.query(Document).filter(
                Document.processed == False,
                Document.created_at >= datetime.utcnow() - timedelta(days=7)
            ).all()

            total_docs = len(documents_to_update)
            if total_docs == 0:
                return {
                    "status": "success",
                    "message": "No documents to update",
                    "documents_processed": 0
                }

            # Process each document
            processed_count = 0
            for i, document in enumerate(documents_to_update):
                progress = (i / total_docs) * 100
                self.update_state(
                    state="PROCESSING",
                    meta={
                        "stage": f"Processing document {i+1}/{total_docs}",
                        "progress": progress,
                        "current_document": document.title
                    }
                )

                # Trigger document processing task
                process_document.delay(str(document.id), str(document.user_id))
                processed_count += 1

            return {
                "status": "success",
                "documents_processed": processed_count,
                "total_documents": total_docs
            }

    except Exception as e:
        logger.error(f"Error updating embeddings: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="app.tasks.rag_tasks.search_similar_content")
def search_similar_content(
    self,
    query: str,
    user_id: str,
    limit: int = 10,
    similarity_threshold: float = 0.7
) -> Dict[str, Any]:
    """Search for similar content using RAG"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Generating query embedding"}
        )

        # Initialize RAG service
        rag_service = RAGService()

        # Generate query embedding
        query_embedding = rag_service.generate_embedding(query)

        self.update_state(
            state="PROCESSING",
            meta={"stage": "Searching vector database"}
        )

        # Search for similar content
        results = rag_service.similarity_search(
            query_embedding,
            user_id=user_id,
            limit=limit,
            threshold=similarity_threshold
        )

        return {
            "status": "success",
            "query": query,
            "results": results,
            "result_count": len(results)
        }

    except Exception as e:
        logger.error(f"Error in similarity search: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "query": query}
        )
        raise


@celery_app.task(bind=True, name="app.tasks.rag_tasks.generate_answer")
def generate_answer(
    self,
    query: str,
    user_id: str,
    context_limit: int = 5
) -> Dict[str, Any]:
    """Generate answer using RAG (retrieve + generate)"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Retrieving relevant content"}
        )

        # First, search for relevant content
        search_result = search_similar_content(
            query=query,
            user_id=user_id,
            limit=context_limit
        )
        context = [result["content"] for result in search_result["results"]]

        self.update_state(
            state="PROCESSING",
            meta={"stage": "Generating answer"}
        )

        # Initialize RAG service
        rag_service = RAGService()

        # Generate answer using retrieved context
        answer = rag_service.generate_answer(query, context)

        # Log the interaction for analytics
        with get_db() as db:
            interaction = Content(
                user_id=user_id,
                content_type="qa_interaction",
                title=f"Q: {query[:50]}...",
                content={
                    "query": query,
                    "answer": answer,
                    "context_used": len(context),
                    "sources": [r.get("document_id") for r in search_result["results"]]
                },
                metadata={
                    "generated_at": datetime.utcnow().isoformat(),
                    "context_count": len(context)
                }
            )
            db.add(interaction)
            db.commit()

        return {
            "status": "success",
            "query": query,
            "answer": answer,
            "context_sources": search_result["results"],
            "context_count": len(context)
        }

    except Exception as e:
        logger.error(f"Error generating answer: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "query": query}
        )
        raise


@celery_app.task(name="app.tasks.rag_tasks.cleanup_old_embeddings")
def cleanup_old_embeddings(days_old: int = 30) -> Dict[str, Any]:
    """Clean up old embeddings from vector database"""
    try:
        from ..core.database import get_db
        from datetime import datetime, timedelta

        cutoff_date = datetime.utcnow() - timedelta(days=days_old)

        with get_db() as db:
            # Find documents to clean up
            old_documents = db.query(Document).filter(
                Document.processed_at < cutoff_date,
                Document.processed == True
            ).all()

            # Initialize RAG service
            rag_service = RAGService()

            cleaned_count = 0
            for document in old_documents:
                # Remove embeddings from vector database
                rag_service.delete_document_embeddings(str(document.id))
                cleaned_count += 1

                # Mark document as not processed
                document.processed = False
                document.processed_at = None

            db.commit()

            return {
                "status": "success",
                "documents_cleaned": cleaned_count,
                "cutoff_date": cutoff_date.isoformat()
            }

    except Exception as e:
        logger.error(f"Error cleaning up old embeddings: {e}")
        raise