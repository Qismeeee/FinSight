import os
import time
from typing import Any, Dict, List
import requests

from app.agents.base_agent import BaseAgent
from app.agents.reranker.simple_rerank import simple_rerank
from app.utils import write_log
from app.utils.function import _add_timestamp, _now_hms, _sources_from_nodes

logger = write_log.setup_logger(__name__)

# ElasticSearch config
ES_HOST = os.getenv("ELASTIC_SEARCH_HOST")
ES_PORT = os.getenv("ELASTIC_SEARCH_PORT")  
ES_ENDPOINT = os.getenv("ENDPOINT_SEARCH")
ES_URL = f"http://{ES_HOST}:{ES_PORT}/{ES_ENDPOINT}" if all([ES_HOST, ES_PORT, ES_ENDPOINT]) else None

class OptimizedResearchAgent(BaseAgent):
    """Simple, fast research agent - no over-engineering"""
    
    def __init__(self, retriever):
        self.retriever = retriever
        self.es_url = ES_URL
        
    def _get_es_nodes(self, query: str, top_k: int = 3) -> List[Any]:
        """Get nodes from ElasticSearch if available"""
        if not self.es_url:
            return []
            
        try:
            params = {
                "q": query,
                "index": "index", 
                "limit": top_k,
                "min_score": 0.1,
                "fuzzy": True
            }
            
            response = requests.get(self.es_url, params=params, timeout=5)
            if response.status_code != 200:
                return []
                
            data = response.json()
            results = data.get("data", [])
            
            # Convert to TextNode-like objects
            from llama_index.core.schema import TextNode
            nodes = []
            for r in results:
                node = TextNode(
                    id_=r.get("id"),
                    text=r.get("text", ""),
                    metadata=r.get("metadata", {})
                )
                node.metadata["_es_score"] = r.get("score", 0.0)
                nodes.append(node)
                
            return nodes
            
        except Exception as e:
            logger.warning(f"ElasticSearch failed: {e}")
            return []
    
    async def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        start_time = time.perf_counter()
        start_ts = _now_hms()
        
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
            t0 = time.perf_counter()
            vector_nodes = self.retriever.retrieve(query)
            _add_timestamp(state, 
                step="Vector_Retrieval", 
                start_ts=_now_hms(), 
                end_ts=_now_hms(),
                duration_sec=time.perf_counter() - t0
            )
            
            # 2. ElasticSearch (parallel if available)
            t0 = time.perf_counter()
            es_nodes = self._get_es_nodes(query, top_k=5)
            if es_nodes:
                _add_timestamp(state,
                    step="ElasticSearch",
                    start_ts=_now_hms(),
                    end_ts=_now_hms(), 
                    duration_sec=time.perf_counter() - t0
                )
            
            # 3. Combine and deduplicate
            all_nodes = vector_nodes + es_nodes
            seen_ids = set()
            unique_nodes = []
            for node in all_nodes:
                node_id = getattr(node, 'id_', None) or node.metadata.get('file_path', '')
                if node_id not in seen_ids:
                    unique_nodes.append(node)
                    seen_ids.add(node_id)
            
            # 4. Simple reranking 
            t0 = time.perf_counter()
            top_nodes = simple_rerank(query, unique_nodes, top_k=5)
            _add_timestamp(state,
                step="Reranking",
                start_ts=_now_hms(),
                end_ts=_now_hms(),
                duration_sec=time.perf_counter() - t0
            )
            
            # 5. Build response
            summary = self._build_summary(top_nodes)
            sources = _sources_from_nodes(top_nodes)
            
            # Add overall timing
            _add_timestamp(state,
                step="Research_Total", 
                start_ts=start_ts,
                end_ts=_now_hms(),
                duration_sec=time.perf_counter() - start_time
            )
            
            return {
                **state,
                "research_findings": {
                    "summary": summary,
                    "sources": sources, 
                    "filtered_nodes": top_nodes
                },
                "current_agent": "research",
                "next_agent": "writer"
            }
            
        except Exception as e:
            logger.error(f"Research failed: {e}")
            return {
                **state,
                "research_findings": {"summary": f"Error: {e}", "sources": []},
                "current_agent": "research", 
                "next_agent": "writer"
            }
    
    def _build_summary(self, nodes: List[Any]) -> str:
        """Build simple summary from top nodes"""
        if not nodes:
            return ""
            
        summaries = []
        for i, node in enumerate(nodes, 1):
            text = getattr(node, 'text', '') or str(node)
            # Truncate long texts
            if len(text) > 800:
                text = text[:800] + "..."
            summaries.append(f"[{i}] {text}")
            
        return "\n\n".join(summaries)