import os
import logging
from typing import List, Dict, Any, Optional, Tuple
import json
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)

class Document:
    """Simple document class"""
    def __init__(self, page_content: str, metadata: Dict[str, Any] = None):
        self.page_content = page_content
        self.metadata = metadata or {}

class SimpleVectorStore:
    """Simplified vector store without heavy ML dependencies"""
    
    def __init__(self):
        self.documents = {}  # doc_id -> Document mapping
        self.storage_file = "documents.json"
        
    async def initialize(self):
        """Initialize simple vector store"""
        try:
            await self._load_documents()
            logger.info("Simple vector store initialized")
        except Exception as e:
            logger.error(f"Failed to initialize vector store: {e}")
            raise
    
    async def _load_documents(self):
        """Load documents from file"""
        try:
            if os.path.exists(self.storage_file):
                with open(self.storage_file, 'r') as f:
                    data = json.load(f)
                    for doc_id, doc_data in data.items():
                        self.documents[doc_id] = Document(
                            page_content=doc_data['content'],
                            metadata=doc_data['metadata']
                        )
                logger.info(f"Loaded {len(self.documents)} documents")
        except Exception as e:
            logger.warning(f"Could not load documents: {e}")
    
    async def _save_documents(self):
        """Save documents to file"""
        try:
            data = {}
            for doc_id, doc in self.documents.items():
                data[doc_id] = {
                    'content': doc.page_content,
                    'metadata': doc.metadata
                }
            with open(self.storage_file, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            logger.error(f"Error saving documents: {e}")
    
    async def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to vector store"""
        if not documents:
            return []
        
        try:
            doc_ids = []
            for doc in documents:
                doc_id = str(uuid.uuid4())
                doc.metadata["created_at"] = datetime.utcnow().isoformat()
                doc.metadata["doc_id"] = doc_id
                self.documents[doc_id] = doc
                doc_ids.append(doc_id)
            
            await self._save_documents()
            logger.info(f"Added {len(documents)} documents")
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
        """Simple keyword-based search"""
        try:
            results = []
            query_lower = query.lower()
            
            for doc in self.documents.values():
                # Apply metadata filters if provided
                if filter_metadata:
                    if not self._matches_filter(doc.metadata, filter_metadata):
                        continue
                
                # Simple keyword matching
                content_lower = doc.page_content.lower()
                score = 0.0
                
                # Count keyword matches
                for word in query_lower.split():
                    if word in content_lower:
                        score += 1.0
                
                if score > 0:
                    results.append((doc, score))
            
            # Sort by score and return top k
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
            for doc_id in doc_ids:
                self.documents.pop(doc_id, None)
            
            await self._save_documents()
            logger.info(f"Deleted {len(doc_ids)} documents")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting documents: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get vector store statistics"""
        return {
            "total_documents": len(self.documents),
            "storage_type": "simple_file_based"
        }