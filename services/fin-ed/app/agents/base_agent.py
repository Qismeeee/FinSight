from abc import ABC, abstractmethod
from typing import Any, Dict, List
import logging

logger = logging.getLogger(__name__)

class BaseAgent(ABC):
    """Base agent class for all agents"""
    
    def __init__(self, name: str = None):
        self.name = name or self.__class__.__name__
        self.logger = logging.getLogger(f"{__name__}.{self.name}")
    
    @abstractmethod
    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Process the state and return updated state"""
        pass
    
    async def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Call the agent"""
        try:
            self.logger.info(f"🤖 {self.name} processing...")
            result = await self.process(state)
            self.logger.info(f"✅ {self.name} completed")
            return result
        except Exception as e:
            self.logger.error(f"❌ {self.name} failed: {e}")
            return {
                **state,
                f"{self.name}_error": str(e),
                "current_agent": self.name,
                "next_agent": None
            }