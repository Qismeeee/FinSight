"""
LLM service for FinSight RAG
Supports OpenAI GPT and local models
"""

import logging
import httpx
from typing import Tuple
from app.core.config import settings

logger = logging.getLogger(__name__)

class LLMService:
    """
    LLM service that supports multiple providers
    Priority: OpenAI GPT-4o-mini > Anthropic Claude > Fallback
    """

    def __init__(self):
        self.provider = self._detect_provider()

    def _detect_provider(self) -> str:
        """Detect available LLM provider"""
        if settings.OPENAI_API_KEY:
            return "openai"
        elif settings.ANTHROPIC_API_KEY:
            return "anthropic"
        else:
            logger.warning("No LLM API key found, using fallback")
            return "fallback"

    async def generate_response(self, prompt: str) -> str:
        """
        Generate response using available LLM provider
        """
        if self.provider == "openai":
            return await self._openai_generate(prompt)
        elif self.provider == "anthropic":
            return await self._anthropic_generate(prompt)
        else:
            return await self._fallback_generate(prompt)

    async def _openai_generate(self, prompt: str) -> str:
        """Generate using OpenAI GPT-4o (Most Powerful)"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "gpt-4o",
                        "messages": [
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ],
                        "max_tokens": 1000,
                        "temperature": 0.7
                    },
                    timeout=60.0
                )

                if response.status_code != 200:
                    logger.error(f"OpenAI API error: {response.status_code}")
                    return await self._fallback_generate(prompt)

                data = response.json()
                return data["choices"][0]["message"]["content"].strip()

        except Exception as e:
            logger.error(f"OpenAI generation error: {e}")
            return await self._fallback_generate(prompt)

    async def _anthropic_generate(self, prompt: str) -> str:
        """Generate using Anthropic Claude"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.ANTHROPIC_API_KEY,
                        "Content-Type": "application/json",
                        "anthropic-version": "2023-06-01"
                    },
                    json={
                        "model": "claude-3-5-sonnet-20241022",
                        "max_tokens": 500,
                        "messages": [
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ]
                    },
                    timeout=30.0
                )

                if response.status_code != 200:
                    logger.error(f"Anthropic API error: {response.status_code}")
                    return await self._fallback_generate(prompt)

                data = response.json()
                return data["content"][0]["text"].strip()

        except Exception as e:
            logger.error(f"Anthropic generation error: {e}")
            return await self._fallback_generate(prompt)

    async def _fallback_generate(self, prompt: str) -> str:
        """
        Fallback generation (NOT production ready!)
        Simple pattern-based response
        """
        logger.warning("Using fallback LLM - NOT production ready!")

        # Extract question from prompt
        if "CÂU HỎI:" in prompt:
            question_start = prompt.find("CÂU HỎI:") + len("CÂU HỎI:")
            question_end = prompt.find("\n\n", question_start)
            if question_end == -1:
                question_end = len(prompt)
            question = prompt[question_start:question_end].strip()
        else:
            question = prompt.strip()

        # Simple pattern matching for common financial questions
        question_lower = question.lower()

        if any(word in question_lower for word in ["tiết kiệm", "tiết kiem", "save"]):
            return "Để tiết kiệm hiệu quả, bạn nên: 1) Lập ngân sách chi tiêu, 2) Tiết kiệm ít nhất 20% thu nhập, 3) Tạo quỹ khẩn cấp, 4) Đầu tư dài hạn. Hãy bắt đầu với những bước nhỏ và kiên trì thực hiện."

        elif any(word in question_lower for word in ["đầu tư", "dau tu", "invest"]):
            return "Đầu tư là cách tốt nhất để tăng trưởng tài sản. Cho người mới bắt đầu: 1) Quỹ chỉ số chứng khoán (VN30), 2) Gửi tiết kiệm có kỳ hạn, 3) Bất động sản. Hãy nghiên cứu kỹ trước khi đầu tư và đa dạng hóa danh mục."

        elif any(word in question_lower for word in ["nợ", "no", "debt", "vay"]):
            return "Quản lý nợ hiệu quả: 1) Liệt kê tất cả khoản nợ, 2) Ưu tiên trả nợ lãi suất cao, 3) Tránh vay tiêu dùng, 4) Đàm phán lại lãi suất nếu có thể. Hãy tạo kế hoạch trả nợ chi tiết và tuân thủ nghiêm túc."

        elif any(word in question_lower for word in ["hóa đơn", "hoa don", "chi tiêu"]):
            return "Kiểm soát hóa đơn và chi tiêu: 1) Ghi chép mọi chi tiêu, 2) Phân loại chi tiêu (cần thiết/thích thú), 3) Sử dụng ứng dụng quản lý tài chính, 4) Xem xét lại các gói đăng ký định kỳ. Việc theo dõi chi tiêu sẽ giúp bạn tiết kiệm hơn."

        else:
            return f"Cảm ơn câu hỏi của bạn về '{question}'. Đây là chủ đề quan trọng trong quản lý tài chính cá nhân. Để có câu trả lời chi tiết nhất, bạn nên cung cấp thêm thông tin cụ thể về tình hình tài chính của mình hoặc hỏi về khía cạnh chi tiết hơn của vấn đề."

# Singleton instance
llm_service = LLMService()

# Convenience function
async def generate_response(prompt: str) -> str:
    return await llm_service.generate_response(prompt)