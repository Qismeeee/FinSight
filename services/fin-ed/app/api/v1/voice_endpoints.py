"""
Voice API endpoints for FinSight.

Provides endpoints for:
- Audio transcription (Speech-to-Text)
- Voice-based chat (transcribe + AI response)
"""

import logging
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, Query, UploadFile, HTTPException, Depends
from pydantic import BaseModel, Field

from app.services.stt_service import (
    STTService,
    TranscriptResult,
    WordTiming,
    get_stt_service,
)
from app.agents.coordinator_agent import (
    AssistantRequest,
    AssistantResponse,
    get_coordinator_agent,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["voice"])


# ==================== Response Models ====================

class TranscriptResponse(BaseModel):
    """Response from audio transcription."""
    text: str = Field(..., description="Transcribed text")
    confidence: float = Field(..., description="Transcription confidence score (0-1)")
    language: str = Field(..., description="Detected/specified language")
    duration_ms: int = Field(..., description="Audio duration in milliseconds")
    words: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Word-level timing information",
    )
    provider: str = Field(..., description="STT provider used")
    latency_ms: int = Field(..., description="Processing latency in milliseconds")


class VoiceChatResponse(BaseModel):
    """Response from voice chat endpoint."""
    transcript: str = Field(..., description="Transcribed user message")
    transcript_confidence: float = Field(
        ..., description="Transcription confidence score"
    )
    response: Dict[str, Any] = Field(
        ..., description="AI assistant response"
    )
    audio_url: Optional[str] = Field(
        None, description="TTS audio URL (future feature)"
    )
    session_id: str = Field(..., description="Chat session ID")
    total_latency_ms: int = Field(..., description="Total processing time")


class VoiceStatusResponse(BaseModel):
    """Response for voice service status."""
    available: bool
    primary_provider: Optional[str]
    fallback_provider: Optional[str]
    supported_formats: List[str]
    supported_languages: List[str]


# ==================== Endpoints ====================

@router.get("/status", response_model=VoiceStatusResponse)
async def get_voice_status(
    stt_service: STTService = Depends(get_stt_service),
) -> VoiceStatusResponse:
    """
    Get voice service status and capabilities.
    
    Returns information about available providers and supported formats.
    """
    return VoiceStatusResponse(
        available=stt_service.is_available(),
        primary_provider=(
            stt_service.primary_provider.name
            if stt_service.primary_provider
            else None
        ),
        fallback_provider=(
            stt_service.fallback_provider.name
            if stt_service.fallback_provider
            else None
        ),
        supported_formats=list(stt_service.SUPPORTED_FORMATS),
        supported_languages=["vi", "en"],  # Vietnamese and English
    )


@router.post("/transcribe", response_model=TranscriptResponse)
async def transcribe_audio(
    audio: UploadFile = File(..., description="Audio file to transcribe"),
    language: str = Query(
        default="vi",
        description="Language code (vi=Vietnamese, en=English)",
        regex="^(vi|en)$",
    ),
    stt_service: STTService = Depends(get_stt_service),
) -> TranscriptResponse:
    """
    Transcribe audio file to text.
    
    Supports multiple audio formats: wav, mp3, webm, ogg, m4a, flac.
    Optimized for Vietnamese language but also supports English.
    
    Returns transcription with confidence score and word-level timing.
    """
    request_id = str(uuid.uuid4())[:8]
    start_time = time.perf_counter()
    
    logger.info(
        f"[{request_id}] Transcribe request: "
        f"filename={audio.filename}, content_type={audio.content_type}, "
        f"language={language}"
    )
    
    # Check service availability
    if not stt_service.is_available():
        raise HTTPException(
            status_code=503,
            detail="Speech-to-text service unavailable. No STT provider configured.",
        )
    
    # Read audio data
    try:
        audio_data = await audio.read()
    except Exception as e:
        logger.error(f"[{request_id}] Failed to read audio file: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to read audio file: {e}")
    
    # Validate audio size
    max_size = 25 * 1024 * 1024  # 25MB limit
    if len(audio_data) > max_size:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file too large. Maximum size: {max_size // 1024 // 1024}MB",
        )
    
    if len(audio_data) < 100:
        raise HTTPException(
            status_code=400,
            detail="Audio file is empty or too small",
        )
    
    # Detect audio format
    audio_format = stt_service.detect_audio_format(
        filename=audio.filename or "",
        content_type=audio.content_type,
    )
    
    logger.info(
        f"[{request_id}] Audio details: "
        f"size={len(audio_data)} bytes, format={audio_format}"
    )
    
    # Transcribe
    try:
        result = await stt_service.transcribe(
            audio_data=audio_data,
            language=language,
            audio_format=audio_format,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        logger.error(f"[{request_id}] Transcription failed: {e}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}")
    
    total_latency = int((time.perf_counter() - start_time) * 1000)
    
    logger.info(
        f"[{request_id}] Transcription complete: "
        f"'{result.text[:50]}...' (conf={result.confidence:.2f}, "
        f"latency={total_latency}ms)"
    )
    
    # Convert words to dict format
    words_data = [
        {
            "word": w.word,
            "start_ms": w.start_ms,
            "end_ms": w.end_ms,
            "confidence": w.confidence,
        }
        for w in result.words
    ]
    
    return TranscriptResponse(
        text=result.text,
        confidence=result.confidence,
        language=result.language,
        duration_ms=result.duration_ms,
        words=words_data,
        provider=result.provider,
        latency_ms=result.latency_ms,
    )


@router.post("/chat", response_model=VoiceChatResponse)
async def voice_chat(
    audio: UploadFile = File(..., description="Audio file containing user message"),
    user_id: str = Query(..., description="User ID"),
    session_id: Optional[str] = Query(
        None, description="Chat session ID (optional, will create new if not provided)"
    ),
    language: str = Query(
        default="vi",
        description="Language code",
        regex="^(vi|en)$",
    ),
    stt_service: STTService = Depends(get_stt_service),
) -> VoiceChatResponse:
    """
    Voice-based chat: transcribe audio and get AI response.
    
    Flow:
    1. Transcribe audio to text
    2. Send transcribed text to AI Coordinator
    3. Return both transcript and AI response
    
    Future: Will include TTS audio URL for response.
    """
    request_id = str(uuid.uuid4())[:8]
    start_time = time.perf_counter()
    
    logger.info(
        f"[{request_id}] Voice chat request: "
        f"user_id={user_id}, session_id={session_id}, language={language}"
    )
    
    # Check service availability
    if not stt_service.is_available():
        raise HTTPException(
            status_code=503,
            detail="Speech-to-text service unavailable",
        )
    
    # Read and validate audio
    try:
        audio_data = await audio.read()
    except Exception as e:
        logger.error(f"[{request_id}] Failed to read audio: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to read audio: {e}")
    
    if len(audio_data) < 100:
        raise HTTPException(status_code=400, detail="Audio file is empty or too small")
    
    if len(audio_data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio file too large (max 25MB)")
    
    # Detect format
    audio_format = stt_service.detect_audio_format(
        filename=audio.filename or "",
        content_type=audio.content_type,
    )
    
    # Step 1: Transcribe audio
    try:
        transcript_result = await stt_service.transcribe(
            audio_data=audio_data,
            language=language,
            audio_format=audio_format,
        )
    except Exception as e:
        logger.error(f"[{request_id}] Transcription failed: {e}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}")
    
    transcribe_time = time.perf_counter() - start_time
    
    logger.info(
        f"[{request_id}] Transcribed: '{transcript_result.text[:80]}...' "
        f"(conf={transcript_result.confidence:.2f}, time={transcribe_time*1000:.0f}ms)"
    )
    
    # Validate transcript
    if not transcript_result.text.strip():
        raise HTTPException(
            status_code=400,
            detail="Could not transcribe audio. Please speak clearly and try again.",
        )
    
    # Low confidence warning (but still process)
    if transcript_result.confidence < 0.5:
        logger.warning(
            f"[{request_id}] Low transcription confidence: {transcript_result.confidence:.2f}"
        )
    
    # Step 2: Send to Coordinator Agent
    coordinator_start = time.perf_counter()
    
    try:
        coordinator = await get_coordinator_agent()
        
        assistant_request = AssistantRequest(
            message=transcript_result.text,
            user_id=user_id,
            session_id=session_id,
            language=language,
            channel="voice",
            metadata={
                "transcription_confidence": transcript_result.confidence,
                "audio_duration_ms": transcript_result.duration_ms,
                "stt_provider": transcript_result.provider,
            },
        )
        
        assistant_response = await coordinator.handle_message(assistant_request)
        
    except Exception as e:
        logger.error(f"[{request_id}] Coordinator failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process message: {e}",
        )
    
    coordinator_time = time.perf_counter() - coordinator_start
    total_time = time.perf_counter() - start_time
    
    logger.info(
        f"[{request_id}] Voice chat complete: "
        f"transcribe={transcribe_time*1000:.0f}ms, "
        f"coordinator={coordinator_time*1000:.0f}ms, "
        f"total={total_time*1000:.0f}ms"
    )
    
    # Build response
    return VoiceChatResponse(
        transcript=transcript_result.text,
        transcript_confidence=transcript_result.confidence,
        response=assistant_response.to_dict(),
        audio_url=None,  # TTS not implemented yet
        session_id=assistant_response.session_id,
        total_latency_ms=int(total_time * 1000),
    )


@router.post("/transcribe/batch")
async def transcribe_batch(
    audio_files: List[UploadFile] = File(..., description="Multiple audio files"),
    language: str = Query(default="vi"),
    stt_service: STTService = Depends(get_stt_service),
) -> List[TranscriptResponse]:
    """
    Batch transcribe multiple audio files.
    
    Processes files sequentially to avoid rate limiting.
    Maximum 10 files per request.
    """
    if len(audio_files) > 10:
        raise HTTPException(
            status_code=400,
            detail="Maximum 10 files per batch request",
        )
    
    if not stt_service.is_available():
        raise HTTPException(
            status_code=503,
            detail="Speech-to-text service unavailable",
        )
    
    results = []
    
    for idx, audio in enumerate(audio_files):
        try:
            audio_data = await audio.read()
            audio_format = stt_service.detect_audio_format(
                filename=audio.filename or "",
                content_type=audio.content_type,
            )
            
            result = await stt_service.transcribe(
                audio_data=audio_data,
                language=language,
                audio_format=audio_format,
            )
            
            words_data = [
                {
                    "word": w.word,
                    "start_ms": w.start_ms,
                    "end_ms": w.end_ms,
                    "confidence": w.confidence,
                }
                for w in result.words
            ]
            
            results.append(TranscriptResponse(
                text=result.text,
                confidence=result.confidence,
                language=result.language,
                duration_ms=result.duration_ms,
                words=words_data,
                provider=result.provider,
                latency_ms=result.latency_ms,
            ))
            
        except Exception as e:
            logger.error(f"Batch transcribe file {idx} failed: {e}")
            # Add error placeholder
            results.append(TranscriptResponse(
                text=f"[Error: {str(e)}]",
                confidence=0.0,
                language=language,
                duration_ms=0,
                words=[],
                provider="error",
                latency_ms=0,
            ))
    
    return results
