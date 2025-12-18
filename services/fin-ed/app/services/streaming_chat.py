import asyncio
import json
from typing import Dict, Any
from fastapi import WebSocket
from app.services.optimized_chat_orchestrator import OptimizedChatOrchestrator
from app.utils.performance_monitor import monitor

class StreamingChatService:
    """Enhanced streaming chat with real-time performance metrics"""
    
    def __init__(self):
        self.active_sessions = {}
    
    async def handle_websocket_chat(self, websocket: WebSocket, session_id: str = None):
        """Handle WebSocket streaming chat"""
        await websocket.accept()
        
        try:
            # Initialize session
            if not session_id:
                session_id = f"session_{len(self.active_sessions)}"
            
            self.active_sessions[session_id] = {
                "websocket": websocket,
                "start_time": asyncio.get_event_loop().time()
            }
            
            # Send welcome message
            await self._send_message(websocket, {
                "type": "system",
                "message": "🤖 Financial Assistant ready! Ask me anything about budgeting, saving, or personal finance.",
                "session_id": session_id
            })
            
            # Handle messages
            while True:
                data = await websocket.receive_text()
                message_data = json.loads(data)
                
                if message_data.get("type") == "chat":
                    await self._process_chat_message(websocket, message_data, session_id)
                elif message_data.get("type") == "ping":
                    await self._send_message(websocket, {"type": "pong"})
                    
        except Exception as e:
            print(f"WebSocket error: {e}")
        finally:
            # Cleanup session
            if session_id in self.active_sessions:
                del self.active_sessions[session_id]
            await websocket.close()
    
    async def _process_chat_message(self, websocket: WebSocket, data: Dict, session_id: str):
        """Process chat message with streaming response"""
        message = data.get("message", "").strip()
        
        if not message:
            return
        
        try:
            # Send thinking indicator
            await self._send_message(websocket, {
                "type": "thinking",
                "message": "🤔 Thinking...",
                "session_id": session_id
            })
            
            # Process with research phase
            await self._send_message(websocket, {
                "type": "research",
                "message": "🔍 Searching financial knowledge base...",
                "session_id": session_id
            })
            
            # Run research
            research_result = await OptimizedChatOrchestrator.run_retriever(message)
            
            if research_result.get("source"):
                await self._send_message(websocket, {
                    "type": "sources_found",
                    "count": len(research_result["source"]),
                    "sources": research_result["source"][:3],  # Top 3 sources
                    "session_id": session_id
                })
            
            # Generate response
            await self._send_message(websocket, {
                "type": "generating",
                "message": "📝 Generating personalized response...",
                "session_id": session_id
            })
            
            # Get final response
            response_data = await OptimizedChatOrchestrator.run_chat_turn(message)
            
            # Send final response
            await self._send_message(websocket, {
                "type": "response",
                "message": response_data.get("final_message", ""),
                "sources": response_data.get("source", []),
                "session_id": session_id,
                "performance": {
                    "response_time_ms": monitor.get_stats().get("avg_duration_ms", 0),
                    "sources_found": len(response_data.get("source", []))
                }
            })
            
            # Update performance metrics
            await self._update_session_metrics(session_id)
            
        except Exception as e:
            await self._send_message(websocket, {
                "type": "error", 
                "message": f"❌ Sorry, I encountered an error: {str(e)}",
                "session_id": session_id
            })
    
    async def _send_message(self, websocket: WebSocket, data: Dict):
        """Send message through WebSocket"""
        try:
            await websocket.send_text(json.dumps(data))
        except Exception:
            pass  # WebSocket might be closed
    
    async def _update_session_metrics(self, session_id: str):
        """Update session performance metrics"""
        if session_id in self.active_sessions:
            session = self.active_sessions[session_id]
            duration = asyncio.get_event_loop().time() - session["start_time"]
            
            # Log performance
            stats = monitor.get_stats()
            if stats.get("count", 0) > 0:
                print(f"Session {session_id}: {duration:.1f}s, {stats.get('avg_duration_ms', 0):.1f}ms avg response")

# Global streaming service
streaming_service = StreamingChatService()