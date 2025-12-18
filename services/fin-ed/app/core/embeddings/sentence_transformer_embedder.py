"""
SentenceTransformer-based embedding service.
Falls back to this when ONNX models are not available.
Supports offline model loading for Docker/air-gapped environments.
"""

import logging
import threading
import os
from pathlib import Path
from typing import List, Optional
import numpy as np

logger = logging.getLogger(__name__)

# Try to import sentence_transformers
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("sentence-transformers not available")


class SentenceTransformerEmbedder:
    """
    Thread-safe singleton embedding service using SentenceTransformers.
    Uses multilingual-e5-base for Vietnamese support.
    
    Supports offline mode:
    - If model_name is a local directory path, loads from there (no network)
    - If allow_remote=False and model not found locally, raises error
    - Set HF_HUB_OFFLINE=1 or TRANSFORMERS_OFFLINE=1 env vars for full offline mode
    """
    
    _instance: Optional['SentenceTransformerEmbedder'] = None
    _lock = threading.Lock()
    _initialized = False
    
    def __new__(cls, model_name: str = None, device: str = None, allow_remote: bool = True):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, model_name: str = None, device: str = None, allow_remote: bool = True):
        if not self._initialized:
            with self._lock:
                if not self._initialized:
                    self.model: Optional[SentenceTransformer] = None
                    self.model_name = model_name or "intfloat/multilingual-e5-base"
                    self.device = device or "cpu"
                    self.allow_remote = allow_remote
                    self.batch_size = 32
                    self._load_error: Optional[str] = None
                    self.__class__._initialized = True
    
    def _resolve_model_path(self) -> str:
        """
        Resolve model path, preferring local paths.
        
        Returns:
            Model path (local directory or HuggingFace model ID)
        """
        local_path = Path(self.model_name)
        if local_path.exists() and local_path.is_dir():
            logger.info(f"Using local model directory: {local_path}")
            return str(local_path)
        
        common_local_paths = [
            f"/app/models/{self.model_name.split('/')[-1]}",
            f"./models/{self.model_name.split('/')[-1]}",
            f"./app/models/{self.model_name.split('/')[-1]}",
        ]
        
        for path in common_local_paths:
            if Path(path).exists():
                logger.info(f"Found model at local path: {path}")
                return path
        
        if not self.allow_remote:
            raise RuntimeError(
                f"Embedding model not found locally and remote download is disabled. "
                f"Searched paths: {self.model_name}, {common_local_paths}. "
                f"Either pre-download the model or set EMBEDDING_ALLOW_REMOTE=true"
            )
        
        logger.info(f"Will download model from HuggingFace: {self.model_name}")
        return self.model_name
    
    def load_model(self):
        """Load the SentenceTransformer model with offline support."""
        if self.model is not None:
            return
        
        if self._load_error:
            raise RuntimeError(self._load_error)
        
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            self._load_error = "sentence-transformers is not installed"
            raise RuntimeError(self._load_error)
        
        with self._lock:
            if self.model is not None:
                return
            
            try:
                model_path = self._resolve_model_path()
                logger.info(f"Loading SentenceTransformer model: {model_path}")
                
                if not self.allow_remote:
                    os.environ.setdefault("HF_HUB_OFFLINE", "1")
                    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
                
                self.model = SentenceTransformer(model_path, device=self.device)
                actual_dim = self.model.get_sentence_embedding_dimension()
                logger.info(f"Model loaded successfully. Embedding dim: {actual_dim}")
                
                # Validate dimension matches expected config (if available)
                try:
                    from app.core.config import settings
                    expected_dim = getattr(settings, 'EMBEDDING_DIM', None)
                    if expected_dim and actual_dim != expected_dim:
                        logger.warning(
                            f"⚠️ Embedding dimension mismatch: model produces {actual_dim}D, "
                            f"but config expects {expected_dim}D. This may cause vector search errors. "
                            f"Update EMBEDDING_DIM={actual_dim} or re-index documents with matching dimension."
                        )
                except Exception:
                    pass  # Config not available, skip validation
            except Exception as e:
                self._load_error = f"Failed to load embedding model: {e}"
                logger.error(self._load_error, exc_info=True)
                raise RuntimeError(self._load_error) from e
    
    def embed_query(self, text: str) -> List[float]:
        """
        Embed a search query.
        
        Args:
            text: Query text (Vietnamese or English)
            
        Returns:
            Embedding vector
        """
        self.load_model()
        
        # For E5 models, add the query prefix
        prefixed_text = f"query: {text}"
        
        embedding = self.model.encode(
            prefixed_text,
            normalize_embeddings=True,
            show_progress_bar=False
        )
        
        return embedding.tolist()
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embed documents with batch processing.
        
        Args:
            texts: List of document texts
            
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []
        
        self.load_model()
        
        # For E5 models, add the passage prefix
        prefixed_texts = [f"passage: {text}" for text in texts]
        
        embeddings = self.model.encode(
            prefixed_texts,
            normalize_embeddings=True,
            batch_size=self.batch_size,
            show_progress_bar=False
        )
        
        return embeddings.tolist()
    
    def embed_classification_query(self, text: str) -> List[float]:
        """Embed a classification query."""
        return self.embed_query(text)
    
    def embed_classification_docs(self, texts: List[str]) -> List[List[float]]:
        """Embed classification documents."""
        return self.embed_documents(texts)


def create_embedder(
    model_path: str = None,
    model_name: str = None,
    device: str = "cpu",
    allow_remote: bool = True
):
    """
    Factory function to create the appropriate embedder.
    
    Tries ONNX first, falls back to SentenceTransformers.
    
    Args:
        model_path: Path to ONNX model file
        model_name: HuggingFace model ID or local directory path
        device: Device for inference (cpu/cuda)
        allow_remote: Allow downloading from HuggingFace (set False for offline)
    """
    # Check if ONNX model exists
    if model_path and Path(model_path).exists():
        try:
            from .gemma_onnx_embedder import GemmaONNXEmbedder
            embedder = GemmaONNXEmbedder()
            embedder.model_path = model_path
            logger.info("Using ONNX embedder")
            return embedder
        except Exception as e:
            logger.warning(f"Failed to load ONNX embedder: {e}")
    
    # Fallback to SentenceTransformers
    if SENTENCE_TRANSFORMERS_AVAILABLE:
        logger.info(f"Using SentenceTransformer embedder (allow_remote={allow_remote})")
        embedder = SentenceTransformerEmbedder(
            model_name=model_name, 
            device=device,
            allow_remote=allow_remote
        )
        return embedder
    
    raise RuntimeError(
        "No embedding backend available. "
        "Install sentence-transformers or provide ONNX model."
    )
