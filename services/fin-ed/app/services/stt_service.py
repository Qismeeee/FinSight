"""
Speech-to-Text Service for FinSight.

Provides abstraction for multiple STT providers with fallback support.
Optimized for Vietnamese language support.
"""

import io
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import AsyncIterator, List, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


# ==================== Data Classes ====================

@dataclass
class WordTiming:
    """Word-level timing information from transcription."""
    word: str
    start_ms: int
    end_ms: int
    confidence: float


@dataclass
class TranscriptResult:
    """Result from speech-to-text transcription."""
    text: str
    confidence: float
    language: str
    duration_ms: int
    words: List[WordTiming] = field(default_factory=list)
    provider: str = ""
    latency_ms: int = 0


# ==================== STT Provider Interface ====================

class STTProvider(ABC):
    """Abstract base class for STT providers."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name for logging."""
        pass
    
    @abstractmethod
    async def transcribe(
        self,
        audio_data: bytes,
        language: str = "vi",
        audio_format: str = "wav",
    ) -> TranscriptResult:
        """
        Transcribe audio data to text.
        
        Args:
            audio_data: Raw audio bytes
            language: Language code (default: Vietnamese)
            audio_format: Audio format (wav, mp3, webm, ogg)
            
        Returns:
            TranscriptResult with transcription
        """
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider is configured and available."""
        pass


# ==================== Whisper Provider ====================

class WhisperProvider(STTProvider):
    """OpenAI Whisper API provider."""
    
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.base_url = settings.OPENAI_BASE_URL or "https://api.openai.com/v1"
        self.model = "whisper-1"
        self._client: Optional[httpx.AsyncClient] = None
    
    @property
    def name(self) -> str:
        return "whisper"
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=60.0,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
        return self._client
    
    async def transcribe(
        self,
        audio_data: bytes,
        language: str = "vi",
        audio_format: str = "wav",
    ) -> TranscriptResult:
        """Transcribe using OpenAI Whisper API."""
        start_time = time.perf_counter()
        
        if not self.is_available():
            raise RuntimeError("Whisper provider not configured (missing OPENAI_API_KEY)")
        
        client = await self._get_client()
        
        # Map format to MIME type
        mime_types = {
            "wav": "audio/wav",
            "mp3": "audio/mpeg",
            "webm": "audio/webm",
            "ogg": "audio/ogg",
            "m4a": "audio/m4a",
            "flac": "audio/flac",
        }
        mime_type = mime_types.get(audio_format, "audio/wav")
        filename = f"audio.{audio_format}"
        
        # Prepare multipart form data
        files = {
            "file": (filename, io.BytesIO(audio_data), mime_type),
        }
        data = {
            "model": self.model,
            "language": language,
            "response_format": "verbose_json",
        }
        
        try:
            response = await client.post(
                f"{self.base_url}/audio/transcriptions",
                files=files,
                data=data,
            )
            response.raise_for_status()
            result = response.json()
            
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            
            # Extract word timings if available
            words = []
            if "words" in result:
                for word_data in result["words"]:
                    words.append(WordTiming(
                        word=word_data.get("word", ""),
                        start_ms=int(word_data.get("start", 0) * 1000),
                        end_ms=int(word_data.get("end", 0) * 1000),
                        confidence=word_data.get("confidence", 0.0),
                    ))
            
            # Calculate duration from audio metadata or segments
            duration_ms = int(result.get("duration", 0) * 1000)
            
            transcript = TranscriptResult(
                text=result.get("text", "").strip(),
                confidence=self._estimate_confidence(result),
                language=result.get("language", language),
                duration_ms=duration_ms,
                words=words,
                provider=self.name,
                latency_ms=latency_ms,
            )
            
            logger.info(
                f"Whisper transcription: '{transcript.text[:50]}...' "
                f"(lang={transcript.language}, conf={transcript.confidence:.2f}, "
                f"latency={latency_ms}ms)"
            )
            
            return transcript
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Whisper API error: {e.response.status_code} - {e.response.text}")
            raise RuntimeError(f"Whisper transcription failed: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Whisper transcription error: {e}")
            raise
    
    def _estimate_confidence(self, result: dict) -> float:
        """Estimate confidence from Whisper response."""
        # Whisper doesn't provide overall confidence, estimate from segments
        segments = result.get("segments", [])
        if not segments:
            return 0.9  # Default high confidence for Whisper
        
        # Average no_speech_prob as inverse confidence indicator
        no_speech_probs = [s.get("no_speech_prob", 0.0) for s in segments]
        if no_speech_probs:
            avg_no_speech = sum(no_speech_probs) / len(no_speech_probs)
            return max(0.0, min(1.0, 1.0 - avg_no_speech))
        
        return 0.9
    
    async def close(self):
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()


# ==================== Deepgram Provider ====================

class DeepgramProvider(STTProvider):
    """Deepgram API provider - excellent for Vietnamese."""
    
    def __init__(self):
        self.api_key = getattr(settings, "DEEPGRAM_API_KEY", None)
        self.base_url = "https://api.deepgram.com/v1"
        self._client: Optional[httpx.AsyncClient] = None
    
    @property
    def name(self) -> str:
        return "deepgram"
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=60.0,
                headers={"Authorization": f"Token {self.api_key}"},
            )
        return self._client
    
    async def transcribe(
        self,
        audio_data: bytes,
        language: str = "vi",
        audio_format: str = "wav",
    ) -> TranscriptResult:
        """Transcribe using Deepgram API."""
        start_time = time.perf_counter()
        
        if not self.is_available():
            raise RuntimeError("Deepgram provider not configured (missing DEEPGRAM_API_KEY)")
        
        client = await self._get_client()
        
        # Map format to content type
        content_types = {
            "wav": "audio/wav",
            "mp3": "audio/mpeg",
            "webm": "audio/webm",
            "ogg": "audio/ogg",
            "m4a": "audio/mp4",
            "flac": "audio/flac",
        }
        content_type = content_types.get(audio_format, "audio/wav")
        
        # Deepgram query parameters
        params = {
            "model": "nova-2",
            "language": language,
            "smart_format": "true",
            "punctuate": "true",
            "diarize": "false",
            "utterances": "false",
        }
        
        try:
            response = await client.post(
                f"{self.base_url}/listen",
                params=params,
                content=audio_data,
                headers={"Content-Type": content_type},
            )
            response.raise_for_status()
            result = response.json()
            
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            
            # Extract from Deepgram response structure
            results = result.get("results", {})
            channels = results.get("channels", [{}])
            alternatives = channels[0].get("alternatives", [{}]) if channels else [{}]
            best_alt = alternatives[0] if alternatives else {}
            
            # Extract word timings
            words = []
            for word_data in best_alt.get("words", []):
                words.append(WordTiming(
                    word=word_data.get("word", ""),
                    start_ms=int(word_data.get("start", 0) * 1000),
                    end_ms=int(word_data.get("end", 0) * 1000),
                    confidence=word_data.get("confidence", 0.0),
                ))
            
            # Get duration from metadata
            metadata = result.get("metadata", {})
            duration_ms = int(metadata.get("duration", 0) * 1000)
            
            transcript = TranscriptResult(
                text=best_alt.get("transcript", "").strip(),
                confidence=best_alt.get("confidence", 0.0),
                language=language,
                duration_ms=duration_ms,
                words=words,
                provider=self.name,
                latency_ms=latency_ms,
            )
            
            logger.info(
                f"Deepgram transcription: '{transcript.text[:50]}...' "
                f"(lang={language}, conf={transcript.confidence:.2f}, "
                f"latency={latency_ms}ms)"
            )
            
            return transcript
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Deepgram API error: {e.response.status_code} - {e.response.text}")
            raise RuntimeError(f"Deepgram transcription failed: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Deepgram transcription error: {e}")
            raise
    
    async def close(self):
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()


# ==================== STT Service ====================

class STTService:
    """
    Main STT service with provider abstraction and fallback support.
    
    Supports:
    - Multiple providers (Whisper, Deepgram)
    - Automatic fallback on failure
    - Vietnamese language optimization
    - Audio format detection
    """
    
    SUPPORTED_FORMATS = {"wav", "mp3", "webm", "ogg", "m4a", "flac"}
    
    def __init__(self):
        self._whisper = WhisperProvider()
        self._deepgram = DeepgramProvider()
        
        # Determine provider order based on config and availability
        self.primary_provider = self._get_primary_provider()
        self.fallback_provider = self._get_fallback_provider()
        
        logger.info(
            f"STTService initialized: primary={self.primary_provider.name if self.primary_provider else 'none'}, "
            f"fallback={self.fallback_provider.name if self.fallback_provider else 'none'}"
        )
    
    def _get_primary_provider(self) -> Optional[STTProvider]:
        """Get primary provider based on config."""
        stt_provider = getattr(settings, "STT_PROVIDER", "whisper").lower()
        
        if stt_provider == "deepgram" and self._deepgram.is_available():
            return self._deepgram
        elif self._whisper.is_available():
            return self._whisper
        elif self._deepgram.is_available():
            return self._deepgram
        
        return None
    
    def _get_fallback_provider(self) -> Optional[STTProvider]:
        """Get fallback provider (different from primary)."""
        if self.primary_provider is None:
            return None
        
        if self.primary_provider.name == "whisper" and self._deepgram.is_available():
            return self._deepgram
        elif self.primary_provider.name == "deepgram" and self._whisper.is_available():
            return self._whisper
        
        return None
    
    def is_available(self) -> bool:
        """Check if any STT provider is available."""
        return self.primary_provider is not None
    
    def detect_audio_format(self, filename: str, content_type: Optional[str] = None) -> str:
        """
        Detect audio format from filename or content type.
        
        Args:
            filename: Original filename
            content_type: MIME content type
            
        Returns:
            Audio format string (wav, mp3, etc.)
        """
        # Try from filename extension
        if filename:
            ext = filename.rsplit(".", 1)[-1].lower()
            if ext in self.SUPPORTED_FORMATS:
                return ext
        
        # Try from content type
        if content_type:
            type_map = {
                "audio/wav": "wav",
                "audio/x-wav": "wav",
                "audio/mpeg": "mp3",
                "audio/mp3": "mp3",
                "audio/webm": "webm",
                "audio/ogg": "ogg",
                "audio/m4a": "m4a",
                "audio/mp4": "m4a",
                "audio/flac": "flac",
            }
            for mime, fmt in type_map.items():
                if mime in content_type.lower():
                    return fmt
        
        # Default to wav
        return "wav"
    
    async def transcribe(
        self,
        audio_data: bytes,
        language: str = "vi",
        audio_format: str = "wav",
    ) -> TranscriptResult:
        """
        Transcribe audio using primary provider with fallback.
        
        Args:
            audio_data: Raw audio bytes
            language: Language code (default: Vietnamese)
            audio_format: Audio format (wav, mp3, webm, ogg)
            
        Returns:
            TranscriptResult with transcription
            
        Raises:
            RuntimeError: If all providers fail
        """
        if not self.is_available():
            raise RuntimeError(
                "No STT provider available. "
                "Configure OPENAI_API_KEY or DEEPGRAM_API_KEY."
            )
        
        # Validate format
        if audio_format not in self.SUPPORTED_FORMATS:
            logger.warning(f"Unsupported audio format '{audio_format}', defaulting to wav")
            audio_format = "wav"
        
        # Validate audio data
        if not audio_data or len(audio_data) < 100:
            raise ValueError("Audio data is empty or too small")
        
        logger.info(
            f"Transcribing audio: {len(audio_data)} bytes, "
            f"format={audio_format}, language={language}"
        )
        
        # Try primary provider
        try:
            result = await self.primary_provider.transcribe(
                audio_data=audio_data,
                language=language,
                audio_format=audio_format,
            )
            return result
            
        except Exception as primary_error:
            logger.warning(
                f"Primary STT provider ({self.primary_provider.name}) failed: {primary_error}"
            )
            
            # Try fallback if available
            if self.fallback_provider:
                try:
                    logger.info(f"Trying fallback provider: {self.fallback_provider.name}")
                    result = await self.fallback_provider.transcribe(
                        audio_data=audio_data,
                        language=language,
                        audio_format=audio_format,
                    )
                    return result
                    
                except Exception as fallback_error:
                    logger.error(
                        f"Fallback STT provider ({self.fallback_provider.name}) failed: {fallback_error}"
                    )
                    raise RuntimeError(
                        f"All STT providers failed. Primary: {primary_error}, "
                        f"Fallback: {fallback_error}"
                    )
            else:
                raise RuntimeError(f"STT transcription failed: {primary_error}")
    
    async def transcribe_stream(
        self,
        audio_stream: AsyncIterator[bytes],
        language: str = "vi",
    ) -> AsyncIterator[TranscriptResult]:
        """
        Stream transcription for real-time audio.
        
        Note: Currently buffers and transcribes in chunks.
        True streaming requires WebSocket support from providers.
        
        Args:
            audio_stream: Async iterator of audio chunks
            language: Language code
            
        Yields:
            TranscriptResult for each processed chunk
        """
        buffer = bytearray()
        chunk_size = 16000 * 2 * 5  # 5 seconds of 16kHz mono audio
        
        async for chunk in audio_stream:
            buffer.extend(chunk)
            
            # Process when buffer is large enough
            if len(buffer) >= chunk_size:
                try:
                    result = await self.transcribe(
                        audio_data=bytes(buffer),
                        language=language,
                        audio_format="wav",
                    )
                    yield result
                except Exception as e:
                    logger.error(f"Stream transcription chunk failed: {e}")
                
                buffer.clear()
        
        # Process remaining buffer
        if buffer:
            try:
                result = await self.transcribe(
                    audio_data=bytes(buffer),
                    language=language,
                    audio_format="wav",
                )
                yield result
            except Exception as e:
                logger.error(f"Stream transcription final chunk failed: {e}")
    
    async def close(self):
        """Close all provider clients."""
        await self._whisper.close()
        await self._deepgram.close()


# ==================== Singleton Instance ====================

_stt_service: Optional[STTService] = None


def get_stt_service() -> STTService:
    """Get or create singleton STTService instance."""
    global _stt_service
    
    if _stt_service is None:
        _stt_service = STTService()
    
    return _stt_service
