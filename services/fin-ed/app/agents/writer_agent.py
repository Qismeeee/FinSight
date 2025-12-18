from typing import Any, Dict, List
from app.agents.base_agent import BaseAgent
import logging

logger = logging.getLogger(__name__)

class WriterAgent(BaseAgent):
    """Simple response generation agent"""
    
    def __init__(self, llm):
        super().__init__("WriterAgent")
        self.llm = llm
    
    async def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Generate response based on research findings"""
        
        research_findings = state.get("research_findings", {})
        user_message = state.get("user_message", "")
        
        # Simple template-based response
        if not research_findings or not research_findings.get("summary"):
            response = self._generate_fallback_response(user_message)
        else:
            response = self._generate_response(user_message, research_findings)
        
        return {
            **state,
            "final_message": response,
            "current_agent": "writer",
            "next_agent": None
        }
    
    def _generate_response(self, query: str, findings: Dict[str, Any]) -> str:
        """Generate response from findings"""
        summary = findings.get("summary", "")
        sources = findings.get("sources", [])
        
        if not summary:
            return self._generate_fallback_response(query)
        
        # Create response with citations
        response = f"Based on the financial documents I found:\n\n{summary}"
        
        if sources:
            response += f"\n\n📚 Source: {sources[0].get('file_name', 'financial document')}"
        
        return response
    
    def _generate_fallback_response(self, query: str) -> str:
        """Generate fallback response when no findings"""
        if "budget" in query.lower():
            return """Budgeting is the foundation of financial wellness. Here are the key steps:

1. **Track your income and expenses** - Understand where your money goes
2. **Set financial goals** - Both short-term and long-term 
3. **Create a spending plan** - Use methods like 50/30/20 rule
4. **Monitor and adjust** - Review regularly and make changes

Would you like me to explain any of these steps in more detail?"""
        
        elif "save" in query.lower() or "saving" in query.lower():
            return """Saving money is crucial for financial security. Here are effective strategies:

**Emergency Fund**
- Save 3-6 months of expenses
- Keep in separate, easily accessible account

**Automated Savings**
- Set up automatic transfers
- Pay yourself first

**Goals-Based Saving**
- Short-term: Vacation, new phone
- Long-term: Retirement, house down payment

Start small and build the habit consistently!"""
        
        else:
            return """I'm here to help with your financial education questions. 

I can provide information about:
- Budgeting and financial planning
- Saving strategies and emergency funds
- Debt management
- Investment basics
- Building good financial habits

What specific financial topic would you like to learn about?"""