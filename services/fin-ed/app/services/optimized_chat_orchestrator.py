from fastapi import WebSocket
from app.agents.pipelines.fast_chat_pipeline import FastChatPipeline
from app.utils.performance_monitor import monitor, track_performance
from app.utils.time_utils import _format_timestamps
from sqlalchemy import create_engine
import os

# Create engine
DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL) if DATABASE_URL else None

# Initialize fast pipeline
if engine:
    fast_pipeline = FastChatPipeline(engine)
else:
    fast_pipeline = None

class OptimizedChatOrchestrator:
    """Optimized orchestrator with performance monitoring"""
    
    @staticmethod
    @track_performance("retrieval", component="vector_search")
    async def run_retriever(message: str):
        if not fast_pipeline:
            return {"info_data": {"error": "Pipeline not initialized"}, "source": []}
        
        nodes = await fast_pipeline.run_retriever(message)
        return {
            "info_data": {
                "query": message,
                "retrieved": len(nodes),
                "performance": monitor.get_stats("retrieval")
            },
            "source": nodes
        }
    
    @staticmethod
    @track_performance("chat_complete", component="full_pipeline") 
    async def run_chat_turn(message: str):
        if not fast_pipeline:
            return {"final_message": "Pipeline not initialized", "source": []}
        
        final_message, src_list, timestamps = await fast_pipeline.run_chat(message)
        ts_text = _format_timestamps(timestamps)
        
        # Add performance summary
        perf_summary = monitor.get_stats()
        if perf_summary.get("count", 0) > 0:
            final_message += f"\n\n*Pipeline processed in {perf_summary.get('avg_duration_ms', 0):.0f}ms*"
        
        return {
            "final_message": final_message,
            "source": src_list or [],
        }
    
    @staticmethod
    @track_performance("chat_stream", component="streaming_pipeline")
    async def run_chat_turn_stream(ws: WebSocket, message: str, session_id: str = None):
        if not fast_pipeline:
            await ws.send_json({"type": "error", "error": "Pipeline not initialized"})
            return
        
        final_message, timestamps = await fast_pipeline.run_stream(ws, message)
        
        # Send performance metrics
        perf_stats = monitor.get_stats()
        await ws.send_json({
            "type": "final",
            "only_text": True,
            "session_id": session_id,
            "final_message": final_message,
            "timestamps": timestamps,
            "performance": perf_stats,
            "content_type": "markdown"
        })
        
        return final_message