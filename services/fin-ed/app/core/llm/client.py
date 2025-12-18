"""
LLM Client with Multi-Model Fallback Strategy for Vietnamese Financial Q&A

Integrates MultiModelLLMService for:
- Priority-based model selection (GPT-4o → Gemini 2.0 → Deepseek → etc.)
- Automatic fallback on failures
- Confidence/complexity-based model routing
- Streaming support
- Token usage tracking
"""

import asyncio
import time
from typing import List, Dict, Union, AsyncGenerator, Optional, Any
import logging

from ..config import settings
from .providers import multi_model_service, MultiModelLLMService
from .prompts import FALLBACK_MESSAGE_VI, FALLBACK_MESSAGE_EN

logger = logging.getLogger(__name__)


class LLMResponse:
    """Structured LLM response with metadata."""
    
    def __init__(
        self,
        answer: str,
        model_used: str,
        tokens_used: int,
        confidence_adjusted: float,
        latency_ms: float,
        success: bool = True,
        error: Optional[str] = None
    ):
        self.answer = answer
        self.model_used = model_used
        self.tokens_used = tokens_used
        self.confidence_adjusted = confidence_adjusted
        self.latency_ms = latency_ms
        self.success = success
        self.error = error
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "answer": self.answer,
            "model_used": self.model_used,
            "tokens_used": self.tokens_used,
            "confidence_adjusted": self.confidence_adjusted,
            "latency_ms": self.latency_ms,
            "success": self.success,
            "error": self.error
        }


class LLMClient:
    """
    LLM Client with multi-model fallback strategy.
    
    Features:
    - Multi-model support via MultiModelLLMService
    - Priority-based fallback (configurable via LLM_MODEL_PRIORITY)
    - Confidence/complexity-based model selection
    - Automatic retry with exponential backoff
    - Streaming support
    - Token usage tracking
    """
    
    def __init__(self, service: Optional[MultiModelLLMService] = None):
        """Initialize LLM client with multi-model service."""
        self.service = service or multi_model_service
        self.client = True  # For compatibility checks
        
        self.default_temperature = settings.LLM_TEMPERATURE
        self.default_max_tokens = settings.LLM_MAX_TOKENS
        
        # Track last used model for compatibility
        self._model_used = None
        
        available = self.service.get_available_models()
        available_list = [k for k, v in available.items() if v["available"]]
        
        logger.info(
            f"LLMClient initialized with MultiModelLLMService. "
            f"Available models: {available_list}"
        )
    
    @property
    def model_used(self) -> str:
        """Get last used model name."""
        return self._model_used or self.service.last_used_model or "unknown"
    
    async def generate(
        self,
        prompt: str = None,
        messages: List[Dict] = None,
        stream: bool = False,
        confidence: float = 1.0,
        complexity: str = "normal",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None,
        language: str = "vi"
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        """
        Generate response with multi-model fallback strategy.
        
        Args:
            prompt: Single prompt string (alternative to messages)
            messages: List of message dicts with 'role' and 'content'
            stream: Whether to stream response
            confidence: Retrieval confidence (0-1) for model selection
            complexity: Query complexity ("normal" or "high")
            temperature: Override default temperature
            max_tokens: Override default max tokens
            model: Specific model to use (optional)
            language: Response language for fallback messages
            
        Returns:
            LLMResponse object or AsyncGenerator if streaming
        """
        # Build messages if only prompt provided
        if messages is None and prompt is not None:
            messages = [{"role": "user", "content": prompt}]
        elif messages is None:
            raise ValueError("Either 'prompt' or 'messages' must be provided")
        
        start_time = time.time()
        
        temp = temperature if temperature is not None else self.default_temperature
        max_tok = max_tokens if max_tokens is not None else self.default_max_tokens
        
        # Get fallback message based on language
        fallback_msg = FALLBACK_MESSAGE_EN if language == "en" else FALLBACK_MESSAGE_VI
        
        try:
            if stream:
                return self._stream_generate(
                    messages, model, temp, max_tok, confidence, complexity, language
                )
            else:
                return await self._generate_with_fallback(
                    messages, model, temp, max_tok, confidence, complexity, start_time, language
                )
        
        except Exception as e:
            logger.exception(f"Unexpected error in generate: {e}")
            latency = (time.time() - start_time) * 1000
            
            if stream:
                return self._stream_error(fallback_msg)
            
            return LLMResponse(
                answer=fallback_msg,
                model_used="none",
                tokens_used=0,
                confidence_adjusted=confidence,
                latency_ms=latency,
                success=False,
                error=str(e)
            )
    
    async def _generate_with_fallback(
        self,
        messages: List[Dict],
        model: Optional[str],
        temperature: float,
        max_tokens: int,
        confidence: float,
        complexity: str,
        start_time: float,
        language: str = "vi"
    ) -> LLMResponse:
        """Generate with automatic multi-model fallback."""
        
        fallback_msg = FALLBACK_MESSAGE_EN if language == "en" else FALLBACK_MESSAGE_VI
        
        try:
            text, model_used, tokens = await self.service.generate(
                messages=messages,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                confidence=confidence,
                complexity=complexity
            )
            
            latency = (time.time() - start_time) * 1000
            self._model_used = model_used
            
            logger.info(
                f"LLM success: model={model_used}, "
                f"tokens={tokens}, latency={latency:.0f}ms"
            )
            
            return LLMResponse(
                answer=text,
                model_used=model_used,
                tokens_used=tokens,
                confidence_adjusted=confidence,
                latency_ms=latency,
                success=True
            )
        
        except Exception as e:
            latency = (time.time() - start_time) * 1000
            logger.error(f"All LLM providers failed: {e}")
            
            return LLMResponse(
                answer=fallback_msg,
                model_used="none",
                tokens_used=0,
                confidence_adjusted=0.0,
                latency_ms=latency,
                success=False,
                error=str(e)
            )
    
    async def _stream_generate(
        self,
        messages: List[Dict],
        model: Optional[str],
        temperature: float,
        max_tokens: int,
        confidence: float,
        complexity: str,
        language: str = "vi"
    ) -> AsyncGenerator[str, None]:
        """
        Stream generation (simplified - uses non-streaming then yields).
        
        Note: Full streaming requires provider-specific implementation.
        This is a compatibility layer that generates fully then yields.
        """
        try:
            text, model_used, tokens = await self.service.generate(
                messages=messages,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                confidence=confidence,
                complexity=complexity
            )
            
            self._model_used = model_used
            
            # Yield in chunks to simulate streaming
            chunk_size = 50
            for i in range(0, len(text), chunk_size):
                yield text[i:i + chunk_size]
                await asyncio.sleep(0.01)
        
        except Exception as e:
            logger.error(f"Streaming failed: {e}")
            fallback_msg = FALLBACK_MESSAGE_EN if language == "en" else FALLBACK_MESSAGE_VI
            yield fallback_msg
    
    async def _stream_error(self, message: str) -> AsyncGenerator[str, None]:
        """Yield error message as stream."""
        yield message
    
    def build_messages(
        self,
        system_prompt: str,
        user_prompt: str,
        history: Optional[List[Dict]] = None
    ) -> List[Dict]:
        """
        Build message list for chat API.
        
        Args:
            system_prompt: System instruction
            user_prompt: User query
            history: Optional conversation history
            
        Returns:
            List of message dicts
        """
        messages = [{"role": "system", "content": system_prompt}]
        
        if history:
            messages.extend(history)
        
        messages.append({"role": "user", "content": user_prompt})
        
        return messages
    
    def get_stats(self) -> Dict[str, Any]:
        """Get LLM service statistics."""
        return self.service.get_stats()
    
    def get_available_models(self) -> Dict[str, Any]:
        """Get available models and their status."""
        return self.service.get_available_models()


# Singleton instance
llm_client = LLMClient()
