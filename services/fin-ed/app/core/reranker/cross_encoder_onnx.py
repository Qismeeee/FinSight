"""ONNX-based cross-encoder reranker for CPU inference.

Example usage:
    >>> reranker = CrossEncoderONNXReranker()
    >>> scores = reranker.rerank(
    ...     query="Lạm phát là gì?",
    ...     passages=[
    ...         "Lạm phát là sự tăng giá chung của hàng hóa và dịch vụ",
    ...         "Thời tiết hôm nay rất đẹp"
    ...     ]
    ... )
    >>> scores[0] > scores[1]
    True
"""

import os
import logging
import threading
from typing import List, Dict, Optional
import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer

logger = logging.getLogger(__name__)


class CrossEncoderONNXReranker:
    """Thread-safe ONNX cross-encoder reranker with lazy loading."""
    
    _instance: Optional['CrossEncoderONNXReranker'] = None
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
                    self.batch_size: int = 16
                    self.__class__._initialized = True
    
    def _load_models(self):
        """Lazy load ONNX model and tokenizer."""
        if self.session is not None:
            return
        
        with self._lock:
            if self.session is not None:
                return
            
            self.model_path = os.getenv(
                "RERANKER_MODEL_PATH",
                "./models/cross-encoder-reranker.onnx"
            )
            self.tokenizer_path = os.getenv(
                "RERANKER_TOKENIZER_PATH",
                "./models/cross-encoder-tokenizer"
            )
            
            if not os.path.exists(self.model_path):
                raise FileNotFoundError(
                    f"ONNX reranker model not found at {self.model_path}. "
                    f"Set RERANKER_MODEL_PATH environment variable."
                )
            
            logger.info(f"Loading ONNX reranker model from {self.model_path}")
            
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
            
            max_length_env = os.getenv("RERANKER_MAX_LENGTH")
            if max_length_env:
                self.max_length = int(max_length_env)
            
            batch_size_env = os.getenv("RERANKER_BATCH_SIZE")
            if batch_size_env:
                self.batch_size = int(batch_size_env)
            
            logger.info("ONNX reranker model loaded successfully")
    
    def _sigmoid(self, x: np.ndarray) -> np.ndarray:
        """Apply sigmoid activation to convert logits to probabilities.
        
        Args:
            x: Input logits
            
        Returns:
            Probabilities in range [0, 1]
        """
        return 1 / (1 + np.exp(-x))
    
    def _score_pairs(
        self,
        query: str,
        passages: List[str]
    ) -> List[float]:
        """Score query-passage pairs.
        
        Args:
            query: Search query
            passages: List of passages to score
            
        Returns:
            List of relevance scores in [0, 1]
        """
        self._load_models()
        
        if not passages:
            return []
        
        pairs = [[query, passage] for passage in passages]
        
        all_scores = []
        
        for i in range(0, len(pairs), self.batch_size):
            batch_pairs = pairs[i:i + self.batch_size]
            
            encoded = self.tokenizer(
                batch_pairs,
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
            
            if "token_type_ids" in encoded:
                token_type_ids = encoded["token_type_ids"].astype(np.int64)
                ort_inputs["token_type_ids"] = token_type_ids
            
            outputs = self.session.run(None, ort_inputs)
            logits = outputs[0]
            
            if logits.ndim == 2:
                logits = logits[:, 0]
            
            scores = self._sigmoid(logits)
            all_scores.extend(scores.tolist())
        
        return all_scores
    
    def rerank(self, query: str, passages: List[str]) -> List[float]:
        """Rerank passages by relevance to query.
        
        Args:
            query: Search query (can be Vietnamese or English)
            passages: List of passages to rerank
            
        Returns:
            List of relevance scores in [0, 1], same order as input
            
        Example:
            >>> reranker = CrossEncoderONNXReranker()
            >>> scores = reranker.rerank(
            ...     query="Lạm phát ảnh hưởng thế nào?",
            ...     passages=[
            ...         "Lạm phát làm tăng giá cả, giảm sức mua",
            ...         "Thời tiết mùa hè rất nóng"
            ...     ]
            ... )
            >>> len(scores)
            2
            >>> 0 <= scores[0] <= 1
            True
        """
        if not passages:
            return []
        
        return self._score_pairs(query, passages)
    
    def rerank_with_metadata(
        self,
        query: str,
        items: List[Dict]
    ) -> List[Dict]:
        """Rerank items with metadata, adding rerank_score field.
        
        Args:
            query: Search query
            items: List of dicts, each must have a 'text' or 'content' field
            
        Returns:
            Same list of items with added 'rerank_score' field, sorted by score descending
            
        Example:
            >>> reranker = CrossEncoderONNXReranker()
            >>> items = [
            ...     {"id": 1, "text": "Lạm phát tăng giá"},
            ...     {"id": 2, "text": "Thời tiết đẹp"}
            ... ]
            >>> ranked = reranker.rerank_with_metadata("lạm phát", items)
            >>> ranked[0]["rerank_score"] > ranked[1]["rerank_score"]
            True
        """
        if not items:
            return []
        
        passages = []
        for item in items:
            text = item.get('text') or item.get('content', '')
            passages.append(text)
        
        scores = self.rerank(query, passages)
        
        for item, score in zip(items, scores):
            item['rerank_score'] = float(score)
        
        items.sort(key=lambda x: x['rerank_score'], reverse=True)
        
        return items
