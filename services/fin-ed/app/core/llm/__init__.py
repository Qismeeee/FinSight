"""
LLM Module - Multi-model fallback client with bilingual support

Supported Models:
- OpenAI: gpt-4o, gpt-4o-mini, gpt-4-turbo
- Google: gemini-2.0-flash, gemini-1.5-pro, gemini-1.5-flash
- Deepseek: deepseek-chat, deepseek-coder
- Local: qwen2.5-vietnamese (via Ollama)
"""

from .client import LLMClient, LLMResponse, llm_client
from .providers import MultiModelLLMService, multi_model_service
from .prompts import (
    # Vietnamese prompts
    RAG_SYSTEM_PROMPT_VI,
    RAG_USER_PROMPT_TEMPLATE_VI,
    CONFIDENCE_LOW_PROMPT_VI,
    CONFIDENCE_MEDIUM_PROMPT_VI,
    COMPLEXITY_HIGH_PROMPT_VI,
    FALLBACK_MESSAGE_VI,
    NO_CONTEXT_MESSAGE_VI,
    # English prompts
    RAG_SYSTEM_PROMPT_EN,
    RAG_USER_PROMPT_TEMPLATE_EN,
    CONFIDENCE_LOW_PROMPT_EN,
    CONFIDENCE_MEDIUM_PROMPT_EN,
    COMPLEXITY_HIGH_PROMPT_EN,
    FALLBACK_MESSAGE_EN,
    NO_CONTEXT_MESSAGE_EN,
    # Functions
    detect_language,
    build_rag_prompt,
    build_no_context_response,
    build_fallback_response,
    build_personalization_context
)

__all__ = [
    "LLMClient",
    "LLMResponse",
    "llm_client",
    "MultiModelLLMService",
    "multi_model_service",
    # Vietnamese
    "RAG_SYSTEM_PROMPT_VI",
    "RAG_USER_PROMPT_TEMPLATE_VI",
    "CONFIDENCE_LOW_PROMPT_VI",
    "CONFIDENCE_MEDIUM_PROMPT_VI",
    "COMPLEXITY_HIGH_PROMPT_VI",
    "FALLBACK_MESSAGE_VI",
    "NO_CONTEXT_MESSAGE_VI",
    # English
    "RAG_SYSTEM_PROMPT_EN",
    "RAG_USER_PROMPT_TEMPLATE_EN",
    "CONFIDENCE_LOW_PROMPT_EN",
    "CONFIDENCE_MEDIUM_PROMPT_EN",
    "COMPLEXITY_HIGH_PROMPT_EN",
    "FALLBACK_MESSAGE_EN",
    "NO_CONTEXT_MESSAGE_EN",
    # Functions
    "detect_language",
    "build_rag_prompt",
    "build_no_context_response",
    "build_fallback_response",
    "build_personalization_context"
]
