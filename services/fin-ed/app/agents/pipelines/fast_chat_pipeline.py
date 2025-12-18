import time
from fastapi import WebSocket

from app.utils import write_log
from app.core.config.llama_settings import LlamaSettings
from app.agents.retriever.fast_index_builder import FastIndexBuilder
from app.agents.research_agent_enhanced import EnhancedResearchAgent as OptimizedResearchAgent
from app.agents.writer_agent import WriterAgent
from app.services.file_service import PdfBase64Encoder

logger = write_log.setup_logger(__name__)

class FastChatPipeline(PdfBase64Encoder):
    """Optimized chat pipeline - simple and fast"""
    
    def __init__(self, engine):
        start_time = time.perf_counter()
        
        # Simple components
        self.llm = LlamaSettings.llm
        
        # Fast index manager 
        self.index_builder = FastIndexBuilder(
            engine=engine,
            docs_path="./resources/docs",
            embed_dim=768,
            pg_schema="public",
            pg_collection="orion_vector_index", 
            docstore_ns="docstore_ns",
            index_ns="index_ns"
        )
        
        # Get retriever
        vector_index = self._get_or_build_index()
        retriever = vector_index.as_retriever(similarity_top_k=10)
        
        # Simple agents
        self.research_agent = OptimizedResearchAgent(retriever)
        self.writer_agent = WriterAgent(self.llm)
        
        elapsed = time.perf_counter() - start_time
        logger.info(f"Fast pipeline initialized in {elapsed:.1f}s")
    
    def _get_or_build_index(self):
        """Get existing index or build new one"""
        try:
            # Try to load existing
            from app.agents.retriever.index_manager import SimpleIndexManager
            manager = SimpleIndexManager()
            return manager.get_index()
        except Exception as e:
            logger.warning(f"Could not load existing index: {e}")
            logger.info("Building new index...")
            return self.index_builder.build(overwrite=True)
    
    async def run_chat(self, message: str) -> tuple:
        """Run complete chat pipeline"""
        try:
            # Research phase
            state = {
                "user_message": message,
                "agent_trace": [],
                "timestamps": []
            }
            
            # Get research findings
            research_result = await self.research_agent(state)
            state.update(research_result)
            
            # Generate response
            writer_result = await self.writer_agent(state)
            state.update(writer_result)
            
            # Extract results
            findings = state.get("research_findings", {})
            src_list, _ = self._build_src_list_consecutive_groups(findings)
            
            return (
                state.get("final_message", ""),
                src_list,
                state.get("timestamps", [])
            )
            
        except Exception as e:
            logger.error(f"Chat pipeline error: {e}")
            return f"Error: {e}", [], []
    
    async def run_stream(self, ws: WebSocket, message: str) -> tuple:
        """Run streaming chat pipeline"""
        try:
            state = {
                "user_message": message, 
                "agent_trace": [],
                "timestamps": [],
                "ws": ws,
                "stream": True
            }
            
            # Research phase
            research_result = await self.research_agent(state)
            state.update(research_result)
            
            # Stream response
            writer_result = await self.writer_agent(state)  
            state.update(writer_result)
            
            return (
                state.get("final_message", ""),
                state.get("timestamps", [])
            )
            
        except Exception as e:
            logger.error(f"Stream pipeline error: {e}")
            await ws.send_json({"type": "error", "error": str(e)})
            return str(e), []
    
    async def run_retriever(self, message: str) -> list:
        """Just run retrieval for debugging"""
        try:
            state = {"user_message": message}
            result = await self.research_agent(state)
            
            findings = result.get("research_findings", {})
            nodes = findings.get("filtered_nodes", [])
            
            # Format for API response
            formatted_nodes = []
            for i, node in enumerate(nodes):
                metadata = getattr(node, 'metadata', {})
                formatted_nodes.append({
                    "id": getattr(node, 'id_', f"node_{i}"),
                    "score": metadata.get('_rerank_score', 0.0),
                    "text": getattr(node, 'text', '')[:500] + "..." if len(getattr(node, 'text', '')) > 500 else getattr(node, 'text', ''),
                    "metadata": {
                        "file_name": metadata.get("file_name", ""),
                        "page": metadata.get("page_number", metadata.get("page_label", "")),
                        "doc_id": getattr(node, 'id_', "")
                    }
                })
            
            return formatted_nodes
            
        except Exception as e:
            logger.error(f"Retriever error: {e}")
            return []