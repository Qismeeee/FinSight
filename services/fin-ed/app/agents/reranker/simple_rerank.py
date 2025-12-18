import os
import numpy as np
import onnxruntime as ort
from tokenizers import BertWordPieceTokenizer
from typing import List, Any, Tuple
from scipy.special import expit

# Paths
ROOT_PATH = os.getenv("WEIGHTS_PATH", "./weights")
MODEL_DIR = os.path.join(ROOT_PATH, "cross-encoder")
ONNX_PATH = os.path.join(MODEL_DIR, "model_quint8_avx2.onnx")

# Global cache
_SESSION = None
_TOKENIZER = None

def _get_session():
    global _SESSION, _TOKENIZER
    if _SESSION is None:
        # Load tokenizer
        with open(os.path.join(MODEL_DIR, "tokenizer_config.json")) as f:
            import json
            config = json.load(f)
        with open(os.path.join(MODEL_DIR, "special_tokens_map.json")) as f:
            tokens = json.load(f)
        
        _TOKENIZER = BertWordPieceTokenizer(
            vocab=os.path.join(MODEL_DIR, "vocab.txt"),
            lowercase=config.get("do_lower_case", True),
            unk_token=tokens.get("unk_token", "[UNK]")
        )
        _TOKENIZER.enable_truncation(512)
        _TOKENIZER.enable_padding(pad_token=tokens.get("pad_token", "[PAD]"))
        
        # Load ONNX model
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.intra_op_num_threads = 4
        _SESSION = ort.InferenceSession(ONNX_PATH, opts, providers=["CPUExecutionProvider"])
    
    return _SESSION, _TOKENIZER

def _get_text(node: Any) -> str:
    """Extract text from various node types"""
    if isinstance(node, str):
        return node
    
    # Try common attributes
    for attr in ("text", "get_content", "get_text"):
        if hasattr(node, attr):
            val = getattr(node, attr)
            if callable(val):
                try:
                    result = val()
                    if isinstance(result, str):
                        return result
                except:
                    continue
            elif isinstance(val, str):
                return val
    
    return str(node)

def rerank_nodes(query: str, nodes: List[Any], top_k: int = 5) -> List[Tuple[Any, float]]:
    """Simple, fast reranking with cross-encoder"""
    if not nodes or not query:
        return [(node, 0.0) for node in nodes[:top_k]]
    
    session, tokenizer = _get_session()
    
    # Prepare pairs
    pairs = [(query.strip(), _get_text(node)) for node in nodes]
    
    # Batch encode
    encoded = tokenizer.encode_batch(pairs)
    
    # Prepare inputs
    input_ids = np.array([enc.ids for enc in encoded], dtype=np.int64)
    attention_mask = np.array([enc.attention_mask for enc in encoded], dtype=np.int64)
    
    # Inference
    outputs = session.run(None, {
        "input_ids": input_ids,
        "attention_mask": attention_mask
    })
    
    # Process scores
    logits = outputs[0]
    if logits.shape[1] == 2:
        scores = logits[:, 1] - logits[:, 0]  # pos - neg
    else:
        scores = logits.squeeze(-1)
    
    # Apply sigmoid if needed
    if np.any(np.abs(scores) > 10):
        scores = expit(scores)
    
    # Sort and return top-k
    scored_nodes = [(node, float(score)) for node, score in zip(nodes, scores)]
    scored_nodes.sort(key=lambda x: x[1], reverse=True)
    
    return scored_nodes[:top_k]

def simple_rerank(query: str, nodes: List[Any], top_k: int = 5) -> List[Any]:
    """Return just the reranked nodes"""
    reranked = rerank_nodes(query, nodes, top_k)
    return [node for node, _ in reranked]