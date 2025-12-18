from typing import Any, Dict, List
from app.core.database_async import get_db
from app.core.config.gemma_embedder_optimized import OptimizedGemmaEmbedder
from app.agents.reranker.simple_rerank import simple_rerank
from app.utils.performance_monitor import track_performance
import logging

logger = logging.getLogger(__name__)

class SimpleRetriever:
    """Fast, simple document retriever using real database"""
    
    def __init__(self):
        self.embedder = OptimizedGemmaEmbedder()
        self.db = None
    
    async def _get_db(self):
        """Get database instance"""
        if not self.db:
            self.db = await get_db()
        return self.db
    
    @track_performance("retrieval", component="vector_search")
    async def retrieve(self, query: str, top_k: int = 5) -> List[Any]:
        """Retrieve relevant documents"""
        db = await self._get_db()
        
        # Generate query embedding
        query_embedding = self.embedder.get_text_embedding(query)
        
        # Search similar documents
        results = await db.search_similar(query_embedding, limit=top_k * 2)  # Get more for reranking
        
        # Convert to TextNode-like objects for compatibility
        from llama_index.core.schema import TextNode
        nodes = []
        for result in results:
            node = TextNode(
                id_=result['id'],
                text=result['content'],
                metadata={
                    'file_name': result['file_name'],
                    'similarity': result['similarity']
                }
            )
            nodes.append(node)
        
        # Rerank results
        if len(nodes) > top_k:
            nodes = simple_rerank(query, nodes, top_k=top_k)
        
        return nodes

class EnhancedOptimizedResearchAgent:
    """Enhanced research agent with real database integration"""
    
    def __init__(self, retriever=None):
        self.retriever = retriever or SimpleRetriever()
        self.max_context_length = 4000
    
    async def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Enhanced research process"""
        query = (state.get("user_message") or "").strip()
        
        if not query:
            return {
                **state,
                "research_findings": {"summary": "", "sources": []},
                "current_agent": "research",
                "next_agent": "writer"
            }
        
        try:
            # 1. Vector retrieval
            nodes = await self.retriever.retrieve(query, top_k=8)
            
            # 2. Build enhanced summary
            summary = self._build_enhanced_summary(query, nodes)
            sources = self._build_sources_list(nodes)
            
            # 3. Add confidence score
            confidence = self._calculate_confidence(nodes)
            
            return {
                **state,
                "research_findings": {
                    "summary": summary,
                    "sources": sources,
                    "confidence": confidence,
                    "retrieved_count": len(nodes),
                    "filtered_nodes": nodes
                },
                "current_agent": "research",
                "next_agent": "writer"
            }
            
        except Exception as e:
            logger.error(f"Research failed: {e}")
            return {
                **state,
                "research_findings": {
                    "summary": f"I encountered an error while searching: {str(e)}",
                    "sources": [],
                    "confidence": 0.0
                },
                "current_agent": "research",
                "next_agent": "writer"
            }
    
    def _build_enhanced_summary(self, query: str, nodes: List[Any]) -> str:
        """Build comprehensive summary from retrieved documents"""
        if not nodes:
            return self._get_fallback_summary(query)
        
        # Group by relevance score
        high_relevance = [n for n in nodes if getattr(n.metadata, 'similarity', 0) > 0.7]
        medium_relevance = [n for n in nodes if 0.5 <= getattr(n.metadata, 'similarity', 0) <= 0.7]
        
        summary_parts = []
        
        if high_relevance:
            summary_parts.append("**Key Information:**")
            for i, node in enumerate(high_relevance[:3], 1):
                text = getattr(node, 'text', '')
                if len(text) > 300:
                    text = text[:300] + "..."
                summary_parts.append(f"{i}. {text}")
        
        if medium_relevance:
            summary_parts.append("\n**Additional Context:**")
            for i, node in enumerate(medium_relevance[:2], 1):
                text = getattr(node, 'text', '')
                if len(text) > 200:
                    text = text[:200] + "..."
                summary_parts.append(f"• {text}")
        
        return "\n\n".join(summary_parts)
    
    def _build_sources_list(self, nodes: List[Any]) -> List[Dict]:
        """Build sources list with metadata"""
        sources = []
        for node in nodes[:5]:  # Top 5 sources
            sources.append({
                "file_name": getattr(node.metadata, 'file_name', 'Financial Document'),
                "similarity": float(getattr(node.metadata, 'similarity', 0.0)),
                "content_preview": getattr(node, 'text', '')[:100] + "..."
            })
        return sources
    
    def _calculate_confidence(self, nodes: List[Any]) -> float:
        """Calculate confidence score based on retrieval results"""
        if not nodes:
            return 0.0
        
        # Use top 3 nodes for confidence calculation
        top_similarities = [
            getattr(n.metadata, 'similarity', 0.0) 
            for n in nodes[:3]
        ]
        
        avg_similarity = sum(top_similarities) / len(top_similarities)
        return min(avg_similarity, 1.0)
    
    def _get_fallback_summary(self, query: str) -> str:
        """Provide fallback information when no documents found"""
        if "budget" in query.lower():
            return """Budgeting is essential for financial health. Key points:

• **Track everything** - Know where your money goes
• **Set realistic goals** - Based on your income and priorities  
• **Use the 50/30/20 rule** - 50% needs, 30% wants, 20% savings
• **Review regularly** - Adjust as your situation changes

Would you like specific budgeting tips for your situation?"""
        
        elif "invest" in query.lower():
            return """Investment basics to get started:

• **Start small** - Begin with what you can afford
• **Diversify** - Don't put all eggs in one basket
• **Think long-term** - Time in market beats timing market
• **Learn continuously** - Understand what you invest in

Consider starting with low-cost index funds while you learn."""
        
        else:
            return """I don't have specific information on that topic in my current knowledge base, but I can help with:

• Basic budgeting and saving strategies
• Understanding different types of accounts
• Building good financial habits
• Getting started with investing

What specific area of personal finance would you like to explore?"""

# Update the optimized research agent
EnhancedResearchAgent = EnhancedOptimizedResearchAgent