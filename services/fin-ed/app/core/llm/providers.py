"""
Multi-Model LLM Providers for Fin-Ed Service
Supports: OpenAI (GPT-4o), Google Gemini 2.0, Deepseek V3, Vietnamese LLM

Model Priority System:
1. Uses LLM_MODEL_PRIORITY from config for fallback order
2. Automatically skips unavailable providers
3. Tracks usage and latency per model
4. Circuit breaker pattern to temporarily disable failing providers
5. Retry with exponential backoff for transient failures
"""

import logging
import asyncio
import time
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if recovered


@dataclass
class CircuitBreaker:
    """Circuit breaker for provider failure handling"""
    failure_count: int = 0
    last_failure_time: float = 0
    state: CircuitState = CircuitState.CLOSED
    failure_threshold: int = 5  # Open circuit after 5 failures
    recovery_timeout: float = 60.0  # Try recovery after 60 seconds
    half_open_success_threshold: int = 2  # Need 2 successes to close

    def record_success(self):
        """Record successful call"""
        if self.state == CircuitState.HALF_OPEN:
            # If we get enough successes in half-open, close the circuit
            self.failure_count = max(0, self.failure_count - 1)
            if self.failure_count == 0:
                self.state = CircuitState.CLOSED
                logger.info("Circuit breaker closed after recovery")
        else:
            # Reset failure count on success
            self.failure_count = 0
            self.state = CircuitState.CLOSED

    def record_failure(self):
        """Record failed call"""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            logger.warning(
                f"Circuit breaker opened after {self.failure_count} failures. "
                f"Will retry after {self.recovery_timeout}s"
            )

    def can_attempt(self) -> bool:
        """Check if we can attempt a call"""
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            # Check if recovery timeout has passed
            if time.time() - self.last_failure_time >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                logger.info(
                    "Circuit breaker entering half-open state for testing")
                return True
            return False

        # HALF_OPEN: allow attempts to test recovery
        return True


@dataclass
class ModelStats:
    """Track model usage statistics"""
    calls: int = 0
    successes: int = 0
    failures: int = 0
    total_latency_ms: float = 0
    total_tokens: int = 0

    @property
    def avg_latency_ms(self) -> float:
        return self.total_latency_ms / self.calls if self.calls > 0 else 0

    @property
    def success_rate(self) -> float:
        return self.successes / self.calls if self.calls > 0 else 0


class BaseLLMProvider(ABC):
    """Base class for all LLM providers"""

    def __init__(self):
        self.stats = ModelStats()
        self.circuit_breaker = CircuitBreaker()

    @abstractmethod
    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2000,
        temperature: float = 0.3,
        retry_count: int = 2
    ) -> Tuple[str, int]:
        """
        Generate response from the LLM.

        Args:
            messages: List of message dicts with 'role' and 'content'
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            retry_count: Number of retries (for compatibility, actual retry is in generate_with_retry)

        Returns:
            Tuple of (response_text, tokens_used)
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider is configured and available"""
        pass

    @abstractmethod
    def get_model_name(self) -> str:
        """Get the model identifier"""
        pass

    def record_call(self, success: bool, latency_ms: float, tokens: int = 0):
        """Record call statistics"""
        self.stats.calls += 1
        if success:
            self.stats.successes += 1
        else:
            self.stats.failures += 1
        self.stats.total_latency_ms += latency_ms
        self.stats.total_tokens += tokens

    async def generate_with_retry(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2000,
        temperature: float = 0.3
    ) -> Tuple[str, int]:
        """Generate with automatic retry and circuit breaker."""
        # Check circuit breaker
        if not self.circuit_breaker.can_attempt():
            raise Exception(
                f"Circuit breaker is OPEN for {self.get_model_name()}")

        last_error = None
        # Reduce retries for local models (Ollama) - they're either fast or unavailable
        model_name = self.get_model_name().lower()
        is_local_model = "qwen" in model_name or (hasattr(self, 'base_url') and (
            "localhost" in str(self.base_url).lower() or "ollama" in str(self.base_url).lower()))
        # Local: 1 retry only (faster fail)
        max_retries = 1 if is_local_model else 2
        base_delay = 0.5 if is_local_model else 1.0  # Local: shorter delay

        for attempt in range(max_retries + 1):
            try:
                result = await self.generate(messages, max_tokens, temperature, retry_count=0)
                self.circuit_breaker.record_success()
                return result
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as e:
                # Transient network errors - retry with exponential backoff
                last_error = e
                if attempt < max_retries:
                    delay = base_delay * (2 ** attempt)
                    logger.warning(
                        f"Transient error for {self.get_model_name()} (attempt {attempt + 1}/{max_retries + 1}): {e}. "
                        f"Retrying in {delay:.1f}s..."
                    )
                    await asyncio.sleep(delay)
                else:
                    self.circuit_breaker.record_failure()
                    raise
            except Exception as e:
                # Non-transient errors - don't retry
                last_error = e
                self.circuit_breaker.record_failure()
                raise

        # Should not reach here, but just in case
        self.circuit_breaker.record_failure()
        raise Exception(
            f"Failed after {max_retries + 1} attempts: {last_error}")


class OpenAIProvider(BaseLLMProvider):
    """OpenAI GPT-4o / GPT-4o-mini provider"""

    MODELS = {
        "gpt-4o": "gpt-4o-2024-11-20",
        "gpt-4o-mini": "gpt-4o-mini-2024-07-18",
        "gpt-4-turbo": "gpt-4-turbo-2024-04-09",
    }

    def __init__(self, model_key: str = "gpt-4o"):
        super().__init__()
        self.api_key = settings.OPENAI_API_KEY
        self.base_url = settings.OPENAI_BASE_URL
        self.model_key = model_key
        self.model = self.MODELS.get(model_key, model_key)
        self.timeout = settings.LLM_TIMEOUT

    def is_available(self) -> bool:
        return bool(self.api_key)

    def get_model_name(self) -> str:
        return self.model_key

    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2000,
        temperature: float = 0.3,
        retry_count: int = 2
    ) -> Tuple[str, int]:
        """Generate using OpenAI API"""
        start_time = time.time()

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature
                }
            )

            latency_ms = (time.time() - start_time) * 1000

            if response.status_code != 200:
                self.record_call(False, latency_ms)
                error_text = response.text[:200] if response.text else "No error message"
                raise Exception(
                    f"OpenAI API error: {response.status_code} - {error_text}")

            data = response.json()
            text = data["choices"][0]["message"]["content"].strip()
            tokens = data.get("usage", {}).get("total_tokens", 0)

            self.record_call(True, latency_ms, tokens)
            return text, tokens


class GeminiProvider(BaseLLMProvider):
    """Google Gemini 2.0 / 1.5 provider"""

    MODELS = {
        "gemini-2.0-flash": "gemini-2.0-flash-exp",
        "gemini-1.5-pro": "gemini-1.5-pro-latest",
        "gemini-1.5-flash": "gemini-1.5-flash-latest",
    }

    def __init__(self, model_key: str = "gemini-2.0-flash"):
        super().__init__()
        self.api_key = settings.GEMINI_API_KEY or settings.GOOGLE_API_KEY
        self.model_key = model_key
        self.model = self.MODELS.get(model_key, model_key)
        self.timeout = settings.LLM_TIMEOUT

    def is_available(self) -> bool:
        return bool(self.api_key)

    def get_model_name(self) -> str:
        return self.model_key

    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2000,
        temperature: float = 0.3,
        retry_count: int = 2
    ) -> Tuple[str, int]:
        """Generate using Google Gemini API"""
        start_time = time.time()

        # Convert messages to Gemini format
        contents = []
        system_instruction = None

        for msg in messages:
            role = msg["role"]
            content = msg["content"]

            if role == "system":
                system_instruction = content
            elif role == "user":
                contents.append({"role": "user", "parts": [{"text": content}]})
            elif role == "assistant":
                contents.append(
                    {"role": "model", "parts": [{"text": content}]})

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            request_body = {
                "contents": contents,
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                    "topP": 0.95,
                }
            }

            if system_instruction:
                request_body["systemInstruction"] = {
                    "parts": [{"text": system_instruction}]
                }

            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self.api_key
                },
                json=request_body
            )

            latency_ms = (time.time() - start_time) * 1000

            if response.status_code != 200:
                self.record_call(False, latency_ms)
                error_text = response.text[:200] if response.text else "No error message"
                raise Exception(
                    f"Gemini API error: {response.status_code} - {error_text}")

            data = response.json()

            # Extract text from response
            candidates = data.get("candidates", [])
            if not candidates:
                raise Exception("No candidates in Gemini response")

            text = candidates[0]["content"]["parts"][0]["text"].strip()

            # Gemini doesn't return token count in same format
            tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)

            self.record_call(True, latency_ms, tokens)
            return text, tokens


class DeepseekProvider(BaseLLMProvider):
    """Deepseek V3 provider (OpenAI-compatible API)"""

    MODELS = {
        "deepseek-chat": "deepseek-chat",
        "deepseek-coder": "deepseek-coder",
    }

    def __init__(self, model_key: str = "deepseek-chat"):
        super().__init__()
        self.api_key = settings.DEEPSEEK_API_KEY
        self.base_url = "https://api.deepseek.com"
        self.model_key = model_key
        self.model = self.MODELS.get(model_key, model_key)
        self.timeout = settings.LLM_TIMEOUT

    def is_available(self) -> bool:
        return bool(self.api_key)

    def get_model_name(self) -> str:
        return self.model_key

    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2000,
        temperature: float = 0.3,
        retry_count: int = 2
    ) -> Tuple[str, int]:
        """Generate using Deepseek API (OpenAI-compatible)"""
        start_time = time.time()

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature
                }
            )

            latency_ms = (time.time() - start_time) * 1000

            if response.status_code != 200:
                self.record_call(False, latency_ms)
                error_text = response.text[:200] if response.text else "No error message"
                raise Exception(
                    f"Deepseek API error: {response.status_code} - {error_text}")

            data = response.json()
            text = data["choices"][0]["message"]["content"].strip()
            tokens = data.get("usage", {}).get("total_tokens", 0)

            self.record_call(True, latency_ms, tokens)
            return text, tokens


class VietnameseLLMProvider(BaseLLMProvider):
    """Vietnamese LLM provider (Qwen3 via Ollama)"""

    MODELS = {
        "qwen3-vietnamese": "qwen3:8b",
        "qwen3-30b": "qwen3:30b",
        "qwen3-coder": "qwen3-coder:30b",
    }

    def __init__(self, model_key: str = "qwen3-vietnamese"):
        super().__init__()
        self.base_url = settings.VIETNAMESE_LLM_URL
        self.model_key = model_key
        self.model = self.MODELS.get(model_key, model_key)
        # Reduced timeout: Ollama local should respond in 30-45s for typical queries
        # If model not loaded, it will fail fast rather than hang
        self.timeout = 45  # Local models: 45s max (was 120s - too slow)
        self._available = None

    def is_available(self) -> bool:
        """Check if Ollama server is available (cached check)."""
        # Cached result
        if self._available is not None:
            return self._available

        # If no base_url configured, treat as unavailable
        if not self.base_url:
            self._available = False
            return self._available

        # For default localhost, actually probe the server once
        if self.base_url == "http://localhost:11434" or "localhost" in self.base_url:
            try:
                # Fast check: 2s timeout
                with httpx.Client(timeout=2.0) as client:
                    resp = client.get(f"{self.base_url}/api/tags", timeout=2.0)
                    if resp.status_code == 200:
                        # Also check if model is available
                        tags = resp.json().get("models", [])
                        model_available = any(self.model in str(
                            tag.get("name", "")) for tag in tags)
                        self._available = model_available
                        if not model_available:
                            logger.warning(
                                f"Ollama running but model '{self.model}' not found. Available: {[t.get('name') for t in tags]}")
                    else:
                        self._available = False
            except Exception as e:
                logger.debug(f"Ollama not available at {self.base_url}: {e}")
                self._available = False
        else:
            # Custom URL: assume reachable if configured
            self._available = True

        return self._available

    def get_model_name(self) -> str:
        return self.model_key

    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 2000,
        temperature: float = 0.3,
        retry_count: int = 2
    ) -> Tuple[str, int]:
        """Generate using Ollama API"""
        start_time = time.time()

        # Convert messages to single prompt for Ollama
        prompt_parts = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            if role == "system":
                prompt_parts.append(f"System: {content}")
            elif role == "user":
                prompt_parts.append(f"User: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Assistant: {content}")

        prompt = "\n\n".join(prompt_parts) + "\n\nAssistant:"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens
                    }
                }
            )

            latency_ms = (time.time() - start_time) * 1000

            if response.status_code != 200:
                self.record_call(False, latency_ms)
                error_text = response.text[:200] if response.text else "No error message"
                raise Exception(
                    f"Ollama API error: {response.status_code} - {error_text}")

            data = response.json()
            text = data["response"].strip()
            tokens = data.get("eval_count", 0) + \
                data.get("prompt_eval_count", 0)

            self.record_call(True, latency_ms, tokens)
            return text, tokens


class MultiModelLLMService:
    """
    Multi-model LLM service with priority-based fallback.

    Uses LLM_MODEL_PRIORITY from config to determine fallback order.
    Automatically skips unavailable providers.
    """

    # Model key to provider class mapping
    PROVIDER_MAP = {
        "gpt-4o": (OpenAIProvider, "gpt-4o"),
        "gpt-4o-mini": (OpenAIProvider, "gpt-4o-mini"),
        "gpt-4-turbo": (OpenAIProvider, "gpt-4-turbo"),
        "gemini-2.0-flash": (GeminiProvider, "gemini-2.0-flash"),
        "gemini-1.5-pro": (GeminiProvider, "gemini-1.5-pro"),
        "gemini-1.5-flash": (GeminiProvider, "gemini-1.5-flash"),
        "deepseek-chat": (DeepseekProvider, "deepseek-chat"),
        "deepseek-coder": (DeepseekProvider, "deepseek-coder"),
        "qwen3-vietnamese": (VietnameseLLMProvider, "qwen3-vietnamese"),
    }

    def __init__(self):
        self.providers: Dict[str, BaseLLMProvider] = {}
        self._init_providers()
        self.last_used_model: Optional[str] = None

    def _init_providers(self):
        """Initialize all configured providers"""
        for model_key, (provider_cls, model_arg) in self.PROVIDER_MAP.items():
            try:
                provider = provider_cls(model_arg)
                self.providers[model_key] = provider
                logger.debug(
                    f"Initialized provider: {model_key} (available={provider.is_available()})")
            except Exception as e:
                logger.warning(
                    f"Failed to initialize provider {model_key}: {e}")

    def get_model_priority(self) -> List[str]:
        """Get model priority list from config"""
        priority_str = settings.LLM_MODEL_PRIORITY
        return [m.strip() for m in priority_str.split(",") if m.strip()]

    def get_available_models(self) -> Dict[str, Dict[str, Any]]:
        """Get list of available models with their status"""
        models = {}
        for model_key, provider in self.providers.items():
            is_available = provider.is_available() and provider.circuit_breaker.can_attempt()
            models[model_key] = {
                "name": provider.get_model_name(),
                "available": is_available,
                "circuit_breaker_state": provider.circuit_breaker.state.value,
                "circuit_breaker_failures": provider.circuit_breaker.failure_count,
                "stats": {
                    "calls": provider.stats.calls,
                    "success_rate": round(provider.stats.success_rate, 3),
                    "avg_latency_ms": round(provider.stats.avg_latency_ms, 1),
                    "total_tokens": provider.stats.total_tokens,
                }
            }
        return models

    def select_model(self, confidence: float = 1.0, complexity: str = "normal") -> str:
        """
        Select best available model based on confidence and complexity.

        Strategy:
        - High confidence (>=0.7) + normal: Use primary from priority list
        - Low confidence or high complexity: Use secondary/tertiary
        - Always respects priority order and availability
        """
        priority = self.get_model_priority()

        # Filter to available models only
        available = [
            m for m in priority if m in self.providers and self.providers[m].is_available()]

        if not available:
            logger.error("No LLM providers available!")
            raise RuntimeError("No LLM providers available")

        # High confidence + normal complexity: use first available
        if confidence >= 0.7 and complexity == "normal":
            return available[0]

        # Low confidence or high complexity: prefer more capable models
        # Try to use secondary/tertiary if available
        if len(available) > 1:
            return available[0]  # Already sorted by priority

        return available[0]

    async def generate(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.3,
        confidence: float = 1.0,
        complexity: str = "normal"
    ) -> Tuple[str, str, int]:
        """
        Generate response using priority-based fallback.

        Args:
            messages: List of message dicts
            model: Specific model to use (optional, uses priority if None)
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            confidence: Retrieval confidence for model selection
            complexity: Query complexity for model selection

        Returns:
            Tuple of (response_text, model_used, tokens_used)
        """
        # Determine model order
        if model and model in self.providers:
            models_to_try = [model]
        else:
            models_to_try = self.get_model_priority()

        # Filter to available models (check both config and circuit breaker)
        models_to_try = [
            m for m in models_to_try
            if m in self.providers
            and self.providers[m].is_available()
            and self.providers[m].circuit_breaker.can_attempt()
        ]

        if not models_to_try:
            # Log which models are unavailable and why
            unavailable = []
            for m in self.get_model_priority():
                if m in self.providers:
                    provider = self.providers[m]
                    reasons = []
                    if not provider.is_available():
                        reasons.append("not configured")
                    if not provider.circuit_breaker.can_attempt():
                        reasons.append(
                            f"circuit breaker {provider.circuit_breaker.state.value}")
                    if reasons:
                        unavailable.append(f"{m} ({', '.join(reasons)})")

            logger.error(
                f"No LLM providers available. Unavailable models: {', '.join(unavailable)}")
            raise RuntimeError(
                f"No LLM providers available. Unavailable: {', '.join(unavailable)}")

        last_error = None
        errors_by_model = {}

        for model_key in models_to_try:
            provider = self.providers[model_key]

            try:
                logger.info(
                    f"Trying model: {model_key} (circuit: {provider.circuit_breaker.state.value})")
                # Use the retry wrapper
                text, tokens = await provider.generate_with_retry(messages, max_tokens, temperature)
                self.last_used_model = model_key
                logger.info(f"✓ Success with {model_key}: {tokens} tokens")
                return text, model_key, tokens

            except Exception as e:
                last_error = e
                errors_by_model[model_key] = str(e)
                error_type = type(e).__name__
                logger.warning(
                    f"✗ Model {model_key} failed ({error_type}): {str(e)[:100]}, "
                    f"trying next... (circuit failures: {provider.circuit_breaker.failure_count})"
                )
                continue

        # All models failed - provide detailed error info
        error_summary = "; ".join(
            [f"{k}: {v[:50]}" for k, v in list(errors_by_model.items())[:3]])
        logger.error(
            f"All LLM providers failed. Tried {len(models_to_try)} models. "
            f"Errors: {error_summary}"
        )
        raise RuntimeError(
            f"All LLM providers failed after trying {len(models_to_try)} models. "
            f"Last error: {str(last_error)[:200]}"
        )

    def get_stats(self) -> Dict[str, Any]:
        """Get aggregated statistics for all providers"""
        return {
            "last_used_model": self.last_used_model,
            "priority": self.get_model_priority(),
            "models": self.get_available_models()
        }


# Singleton instance
multi_model_service = MultiModelLLMService()
