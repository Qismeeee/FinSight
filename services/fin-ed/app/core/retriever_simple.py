import logging
from typing import List, Dict, Any, Tuple

logger = logging.getLogger(__name__)

class SimpleRetriever:
    """Simple retriever without ML dependencies"""
    
    def __init__(self, vector_store):
        self.vector_store = vector_store
        
    async def initialize(self):
        """Initialize simple retriever"""
        logger.info("Simple retriever initialized")
        
    def retrieve(
        self, 
        query: str, 
        k: int = 8,
        use_reranking: bool = False,
        filter_metadata: Dict[str, Any] = None
    ) -> List[Tuple[Dict[str, Any], float]]:
        """Simple keyword-based retrieval"""
        try:
            # Use the simple vector store's similarity search
            results = self.vector_store.similarity_search(
                query, 
                k,
                filter_metadata
            )
            
            if not results:
                logger.warning(f"No results found for query: {query}")
                return []
            
            # Convert to expected format
            formatted_results = []
            for doc, score in results:
                doc_dict = {
                    "page_content": doc.page_content,
                    "metadata": doc.metadata
                }
                formatted_results.append((doc_dict, score))
            
            logger.info(f"Retrieved {len(formatted_results)} documents")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error in retrieval: {e}")
            return []
    
    def get_retrieval_stats(self, results: List[Tuple[Dict[str, Any], float]]) -> Dict[str, Any]:
        """Get simple retrieval statistics"""
        if not results:
            return {"num_results": 0}
        
        scores = [score for _, score in results]
        
        return {
            "num_results": len(results),
            "avg_score": sum(scores) / len(scores) if scores else 0,
            "max_score": max(scores) if scores else 0,
            "min_score": min(scores) if scores else 0
        }