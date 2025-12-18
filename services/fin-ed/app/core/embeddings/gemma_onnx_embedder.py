"""ONNX-based embedding service for efficient CPU inference.

Example usage:
    >>> embedder = GemmaONNXEmbedder()
    >>> query_vec = embedder.embed_query("Lạm phát là gì?")
    >>> doc_vecs = embedder.embed_documents([
    ...     "Lạm phát là sự tăng giá chung của hàng hóa",
    ...     "Ngân hàng trung ương kiểm soát lạm phát"
    ... ])
"""

import os
import logging
import threading
from typing import List, Optional
import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer

logger = logging.getLogger(__name__)


class GemmaONNXEmbedder:
    """Thread-safe singleton ONNX embedding service with lazy loading."""
    
    _instance: Optional['GemmaONNXEmbedder'] = None
    _lock = threading.Lock()
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            with self._lock:
                if not self._initialized:
                    self.session: Optional[ort.InferenceSession] = None
                    self.tokenizer: Optional[AutoTokenizer] = None
                    self.model_path: Optional[str] = None
                    self.tokenizer_path: Optional[str] = None
                    self.max_length: int = 512
                    self.batch_size: int = 64
                    self.__class__._initialized = True
    
    def _load_models(self):
        """Lazy load ONNX model and tokenizer."""
        if self.session is not None:
            return
        
        with self._lock:
            if self.session is not None:
                return
            
            self.model_path = os.getenv(
                "EMBEDDING_MODEL_PATH",
                "./models/gemma-embedding.onnx"
            )
            self.tokenizer_path = os.getenv(
                "EMBEDDING_TOKENIZER_PATH",
                "./models/gemma-tokenizer"
            )
            
            if not os.path.exists(self.model_path):
                raise FileNotFoundError(
                    f"ONNX model not found at {self.model_path}. "
                    f"Set EMBEDDING_MODEL_PATH environment variable."
                )
            
            logger.info(f"Loading ONNX embedding model from {self.model_path}")
            
            sess_options = ort.SessionOptions()
            sess_options.intra_op_num_threads = 4
            sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            
            self.session = ort.InferenceSession(
                self.model_path,
                sess_options=sess_options,
                providers=['CPUExecutionProvider']
            )
            
            logger.info(f"Loading tokenizer from {self.tokenizer_path}")
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.tokenizer_path,
                trust_remote_code=True
            )
            
            logger.info("ONNX embedding model loaded successfully")
    
    def _mean_pooling(
        self,
        token_embeddings: np.ndarray,
        attention_mask: np.ndarray
    ) -> np.ndarray:
        """Apply mean pooling to token embeddings.
        
        Args:
            token_embeddings: Shape (batch_size, seq_len, hidden_size)
            attention_mask: Shape (batch_size, seq_len)
            
        Returns:
            Pooled embeddings of shape (batch_size, hidden_size)
        """
        input_mask_expanded = np.expand_dims(attention_mask, -1).astype(np.float32)
        sum_embeddings = np.sum(token_embeddings * input_mask_expanded, axis=1)
        sum_mask = np.clip(np.sum(input_mask_expanded, axis=1), a_min=1e-9, a_max=None)
        return sum_embeddings / sum_mask
    
    def _normalize(self, embeddings: np.ndarray) -> np.ndarray:
        """L2 normalize embeddings.
        
        Args:
            embeddings: Shape (batch_size, hidden_size) or (hidden_size,)
            
        Returns:
            Normalized embeddings
        """
        if embeddings.ndim == 1:
            norm = np.linalg.norm(embeddings)
            return embeddings / max(norm, 1e-9)
        else:
            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            return embeddings / np.maximum(norms, 1e-9)
    
    def _encode(self, texts: List[str], prefix: str = "") -> List[List[float]]:
        """Internal method to encode texts to embeddings.
        
        Args:
            texts: List of input texts
            prefix: Prefix to add to each text (e.g., "query: ", "passage: ")
            
        Returns:
            List of embedding vectors
        """
        self._load_models()
        
        if not texts:
            return []
        
        prefixed_texts = [prefix + text for text in texts]
        
        encoded = self.tokenizer(
            prefixed_texts,
            padding=True,
            truncation=True,
            max_length=self.max_length,
            return_tensors="np"
        )
        
        input_ids = encoded["input_ids"].astype(np.int64)
        attention_mask = encoded["attention_mask"].astype(np.int64)
        
        ort_inputs = {
            "input_ids": input_ids,
            "attention_mask": attention_mask
        }
        
        outputs = self.session.run(None, ort_inputs)
        token_embeddings = outputs[0]
        
        pooled = self._mean_pooling(token_embeddings, attention_mask)
        normalized = self._normalize(pooled)
        
        return normalized.tolist()
    
    def embed_query(self, text: str) -> List[float]:
        """Embed a search query.
        
        Args:
            text: Query text (can be Vietnamese or English)
            
        Returns:
            Embedding vector of length hidden_size
            
        Example:
            >>> embedder = GemmaONNXEmbedder()
            >>> vec = embedder.embed_query("Lạm phát ảnh hưởng thế nào đến kinh tế?")
            >>> len(vec)
            384
        """
        result = self._encode([text], prefix="query: ")
        return result[0] if result else []
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed documents with batch processing.
        
        Args:
            texts: List of document texts
            
        Returns:
            List of embedding vectors
            
        Example:
            >>> embedder = GemmaONNXEmbedder()
            >>> docs = [
            ...     "Lạm phát là sự tăng giá chung",
            ...     "Ngân hàng trung ương kiểm soát lạm phát"
            ... ]
            >>> vecs = embedder.embed_documents(docs)
            >>> len(vecs)
            2
        """
        if not texts:
            return []
        
        all_embeddings = []
        
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            batch_embeddings = self._encode(batch, prefix="passage: ")
            all_embeddings.extend(batch_embeddings)
        
        return all_embeddings
    
    def embed_classification_query(self, text: str) -> List[float]:
        """Embed a classification query.
        
        Args:
            text: Query text for classification task
            
        Returns:
            Embedding vector
            
        Example:
            >>> embedder = GemmaONNXEmbedder()
            >>> vec = embedder.embed_classification_query("Phân loại câu hỏi về lạm phát")
            >>> len(vec) > 0
            True
        """
        result = self._encode([text], prefix="cls_query: ")
        return result[0] if result else []
    
    def embed_classification_docs(self, texts: List[str]) -> List[List[float]]:
        """Embed classification documents with batch processing.
        
        Args:
            texts: List of document texts for classification
            
        Returns:
            List of embedding vectors
            
        Example:
            >>> embedder = GemmaONNXEmbedder()
            >>> docs = ["Kinh tế vĩ mô", "Tài chính cá nhân"]
            >>> vecs = embedder.embed_classification_docs(docs)
            >>> len(vecs) == 2
            True
        """
        if not texts:
            return []
        
        all_embeddings = []
        
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            batch_embeddings = self._encode(batch, prefix="cls_doc: ")
            all_embeddings.extend(batch_embeddings)
        
        return all_embeddings
