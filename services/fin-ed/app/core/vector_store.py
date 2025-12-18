import os
import logging
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from datetime import datetime
import uuid

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer
import faiss
from langchain.schema import Document

from app.core.config import settings

logger = logging.getLogger(__name__)

class VectorStore:
    """Hybrid vector store using ChromaDB + FAISS for optimal performance"""
    
    def __init__(self):
        self.embedding_model = None
        self.chroma_client = None
        self.collection = None
        self.faiss_index = None
        self.document_store = {}  # doc_id -> Document mapping
        
    async def initialize(self):
        """Initialize embedding model and vector databases"""
        try:
            # Load embedding model
            logger.info(f"Loading embedding model: {settings.embedding_model}")
            self.embedding_model = SentenceTransformer(
                settings.embedding_model,
                device=settings.embedding_device
            )
            
            # Initialize ChromaDB
            self.chroma_client = chromadb.PersistentClient(
                path=settings.chroma_persist_directory,
                settings=ChromaSettings(anonymized_telemetry=False)
            )
            
            # Get or create collection
            self.collection = self.chroma_client.get_or_create_collection(
                name="financial_education",
                metadata={"hnsw:space": "cosine"}
            )
            
            # Initialize FAISS index
            embedding_dim = self.embedding_model.get_sentence_embedding_dimension()
            self.faiss_index = faiss.IndexFlatIP(embedding_dim)  # Inner product for cosine similarity
            
            # Load existing documents if any
            await self._load_existing_documents()
            
            logger.info("Vector store initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize vector store: {e}")
            raise
    
    async def _load_existing_documents(self):
        """Load existing documents from ChromaDB into FAISS"""
        try:
            # Get all documents from ChromaDB
            result = self.collection.get(include=["embeddings", "metadatas", "documents"])
            
            if result["ids"]:
                # Rebuild FAISS index
                embeddings = np.array(result["embeddings"]).astype('float32')
                self.faiss_index.add(embeddings)
                
                # Rebuild document store
                for i, doc_id in enumerate(result["ids"]):
                    self.document_store[doc_id] = Document(
                        page_content=result["documents"][i],
                        metadata=result["metadatas"][i]
                    )
                
                logger.info(f"Loaded {len(result['ids'])} existing documents")
            
        except Exception as e:
            logger.warning(f"Could not load existing documents: {e}")
    
    def generate_embeddings(self, texts: List[str]) -> np.ndarray:
        """Generate embeddings for texts"""
        try:
            embeddings = self.embedding_model.encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True  # For cosine similarity
            )
            return embeddings.astype('float32')
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise
    
    async def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to vector store"""
        if not documents:
            return []
        
        try:
            # Generate document IDs
            doc_ids = [str(uuid.uuid4()) for _ in documents]
            
            # Extract text content
            texts = [doc.page_content for doc in documents]
            
            # Generate embeddings
            embeddings = self.generate_embeddings(texts)
            
            # Prepare metadata with timestamps
            metadatas = []
            for doc in documents:
                metadata = doc.metadata.copy()
                metadata["created_at"] = datetime.utcnow().isoformat()
                metadata["doc_id"] = doc_ids[len(metadatas)]
                metadatas.append(metadata)
            
            # Add to ChromaDB (persistent storage)
            self.collection.add(
                ids=doc_ids,
                embeddings=embeddings.tolist(),
                documents=texts,
                metadatas=metadatas
            )
            
            # Add to FAISS (fast search)
            self.faiss_index.add(embeddings)
            
            # Update document store
            for doc_id, doc in zip(doc_ids, documents):
                self.document_store[doc_id] = doc
            
            logger.info(f"Added {len(documents)} documents to vector store")
            return doc_ids
            
        except Exception as e:
            logger.error(f"Error adding documents: {e}")
            raise
    
    def similarity_search(
        self, 
        query: str, 
        k: int = 5,
        filter_metadata: Dict[str, Any] = None
    ) -> List[Tuple[Document, float]]:
        """Search for similar documents"""
        try:
            # Generate query embedding
            query_embedding = self.generate_embeddings([query])[0]
            
            # Search with FAISS (fast)
            scores, indices = self.faiss_index.search(
                query_embedding.reshape(1, -1), 
                min(k * 2, self.faiss_index.ntotal)  # Get more results for filtering
            )
            
            # Get corresponding documents
            results = []
            doc_ids = list(self.document_store.keys())
            
            for score, idx in zip(scores[0], indices[0]):
                if idx < len(doc_ids):
                    doc_id = doc_ids[idx]
                    doc = self.document_store[doc_id]
                    
                    # Apply metadata filters if provided
                    if filter_metadata:
                        if not self._matches_filter(doc.metadata, filter_metadata):
                            continue
                    
                    results.append((doc, float(score)))
            
            # Sort by score (descending) and return top k
            results.sort(key=lambda x: x[1], reverse=True)
            return results[:k]
            
        except Exception as e:
            logger.error(f"Error in similarity search: {e}")
            return []
    
    def _matches_filter(self, metadata: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        """Check if document metadata matches filters"""
        for key, value in filters.items():
            if key not in metadata or metadata[key] != value:
                return False
        return True
    
    async def delete_documents(self, doc_ids: List[str]) -> bool:
        """Delete documents from vector store"""
        try:
            # Delete from ChromaDB
            self.collection.delete(ids=doc_ids)
            
            # Remove from document store
            for doc_id in doc_ids:
                self.document_store.pop(doc_id, None)
            
            # Rebuild FAISS index (expensive but necessary)
            await self._rebuild_faiss_index()
            
            logger.info(f"Deleted {len(doc_ids)} documents")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting documents: {e}")
            return False
    
    async def _rebuild_faiss_index(self):
        """Rebuild FAISS index from ChromaDB data"""
        try:
            # Clear current index
            embedding_dim = self.embedding_model.get_sentence_embedding_dimension()
            self.faiss_index = faiss.IndexFlatIP(embedding_dim)
            
            # Reload from ChromaDB
            await self._load_existing_documents()
            
        except Exception as e:
            logger.error(f"Error rebuilding FAISS index: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get vector store statistics"""
        return {
            "total_documents": len(self.document_store),
            "faiss_index_size": self.faiss_index.ntotal if self.faiss_index else 0,
            "embedding_dimension": self.embedding_model.get_sentence_embedding_dimension() if self.embedding_model else 0,
            "embedding_model": settings.embedding_model
        }