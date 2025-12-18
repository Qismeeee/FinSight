#!/usr/bin/env python3
"""
Automated ONNX Model Download Script for FinSight RAG Pipeline

Downloads and converts embedding and reranker models to ONNX format.

Usage:
    python scripts/download_models.py
    python scripts/download_models.py --model embedding
    python scripts/download_models.py --model reranker
    python scripts/download_models.py --use-bge  # Use better quality BGE models
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Model configurations
MODELS = {
    "embedding": {
        "default": {
            "hf_model": "intfloat/multilingual-e5-base",
            "task": "feature-extraction",
            "dim": 768,
            "output_prefix": "embedding",
        },
        "bge": {
            "hf_model": "BAAI/bge-m3",
            "task": "feature-extraction",
            "dim": 1024,
            "output_prefix": "embedding",
        },
    },
    "reranker": {
        "default": {
            "hf_model": "cross-encoder/ms-marco-MiniLM-L-6-v2",
            "task": "text-classification",
            "dim": 384,
            "output_prefix": "reranker",
        },
        "bge": {
            "hf_model": "BAAI/bge-reranker-v2-m3",
            "task": "text-classification",
            "dim": 768,
            "output_prefix": "reranker",
        },
    },
}


def check_dependencies():
    """Check if required packages are installed"""
    logger.info("Checking dependencies...")

    required_packages = ["optimum", "onnxruntime", "transformers"]
    missing = []

    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing.append(package)

    # Check specific optimum packages
    try:
        import optimum
        logger.info("✅ optimum installed")
    except ImportError:
        missing.append("optimum[exporters]")

    try:
        import onnxruntime
        logger.info("✅ onnxruntime installed")
    except ImportError:
        missing.append("onnxruntime")

    try:
        import transformers
        logger.info("✅ transformers installed")
    except ImportError:
        missing.append("transformers")

    if missing:
        logger.error(f"Missing packages: {', '.join(missing)}")
        logger.info("Install with: pip install optimum[exporters] onnxruntime transformers")
        return False

    logger.info("✅ All dependencies installed")
    return True


def download_and_convert(model_type: str, variant: str = "default"):
    """
    Download HuggingFace model and convert to ONNX
    
    Args:
        model_type: "embedding" or "reranker"
        variant: "default" or "bge"
    """
    if model_type not in MODELS:
        raise ValueError(f"Unknown model type: {model_type}")
    
    config = MODELS[model_type][variant]
    hf_model = config["hf_model"]
    task = config["task"]
    output_prefix = config["output_prefix"]
    
    logger.info(f"🔽 Downloading {model_type} model: {hf_model}")
    
    # Create temp directory
    temp_dir = Path(f"temp_{output_prefix}_{variant}_onnx")
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    
    # Export to ONNX using optimum-cli
    try:
        cmd = [
            "optimum-cli", "export", "onnx",
            "--model", hf_model,
            "--task", task,
            "--optimize", "O3",
            "--batch_size", "1",
            str(temp_dir),
        ]
        
        logger.info(f"Running: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True
        )
        
        logger.info("✅ Model converted to ONNX successfully")
        
    except subprocess.CalledProcessError as e:
        logger.error(f"❌ Failed to convert model: {e}")
        logger.error(f"STDOUT: {e.stdout}")
        logger.error(f"STDERR: {e.stderr}")
        return False
    
    # Copy files to models directory
    models_dir = Path("app/models")
    models_dir.mkdir(exist_ok=True, parents=True)
    
    files_to_copy = {
        "model.onnx": f"{output_prefix}-model.onnx",
        "tokenizer.json": f"{output_prefix}-tokenizer.json",
        "tokenizer_config.json": f"{output_prefix}-tokenizer-config.json",
    }
    
    for src_name, dst_name in files_to_copy.items():
        src = temp_dir / src_name
        dst = models_dir / dst_name
        
        if src.exists():
            shutil.copy2(src, dst)
            size_mb = dst.stat().st_size / (1024 * 1024)
            logger.info(f"✅ Copied {dst_name} ({size_mb:.1f} MB)")
        else:
            logger.warning(f"⚠️  File not found: {src_name}")
    
    # Clean up temp directory
    shutil.rmtree(temp_dir)
    logger.info(f"🧹 Cleaned up temporary files")
    
    return True


def verify_models():
    """Verify that all required model files exist"""
    logger.info("🔍 Verifying model files...")
    
    models_dir = Path("app/models")
    required_files = [
        "embedding-model.onnx",
        "embedding-tokenizer.json",
        "reranker-model.onnx",
        "reranker-tokenizer.json",
    ]
    
    missing = []
    total_size = 0
    
    for filename in required_files:
        filepath = models_dir / filename
        if filepath.exists():
            size_mb = filepath.stat().st_size / (1024 * 1024)
            total_size += size_mb
            logger.info(f"✅ {filename} ({size_mb:.1f} MB)")
        else:
            missing.append(filename)
            logger.error(f"❌ Missing: {filename}")
    
    if missing:
        logger.error(f"❌ {len(missing)} files missing")
        return False
    
    logger.info(f"✅ All model files present (Total: {total_size:.1f} MB)")
    return True


def create_gitignore():
    """Create .gitignore in models directory"""
    models_dir = Path("app/models")
    gitignore = models_dir / ".gitignore"
    
    content = """# Ignore ONNX models (too large for git)
*.onnx

# Ignore tokenizer files (can be regenerated)
*.json

# Keep README and scripts
!README.md
"""
    
    gitignore.write_text(content)
    logger.info("✅ Created .gitignore in models directory")


def main():
    parser = argparse.ArgumentParser(description="Download ONNX models for RAG pipeline")
    parser.add_argument(
        "--model",
        choices=["embedding", "reranker", "all"],
        default="all",
        help="Which model to download (default: all)"
    )
    parser.add_argument(
        "--use-bge",
        action="store_true",
        help="Use higher-quality BGE models (larger, slower)"
    )
    parser.add_argument(
        "--skip-verify",
        action="store_true",
        help="Skip verification after download"
    )
    
    args = parser.parse_args()
    
    logger.info("=" * 60)
    logger.info("📦 FinSight RAG ONNX Model Downloader")
    logger.info("=" * 60)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Determine variant
    variant = "bge" if args.use_bge else "default"
    
    if variant == "bge":
        logger.warning("⚠️  Using BGE models: better quality but larger & slower")
    
    # Download models
    models_to_download = []
    if args.model == "all":
        models_to_download = ["embedding", "reranker"]
    else:
        models_to_download = [args.model]
    
    success = True
    for model_type in models_to_download:
        logger.info(f"\n{'='*60}")
        logger.info(f"Processing {model_type} model ({variant} variant)")
        logger.info(f"{'='*60}\n")
        
        if not download_and_convert(model_type, variant):
            success = False
            logger.error(f"❌ Failed to download {model_type} model")
    
    if not success:
        logger.error("\n❌ Some models failed to download")
        sys.exit(1)
    
    # Create .gitignore
    create_gitignore()
    
    # Verify installation
    if not args.skip_verify:
        logger.info(f"\n{'='*60}")
        if verify_models():
            logger.info("✅ All models downloaded and verified successfully!")
            logger.info(f"{'='*60}\n")
            
            logger.info("📝 Next steps:")
            logger.info("1. Update docker-compose.yml to mount models volume")
            logger.info("2. Set OPENAI_API_KEY in .env")
            logger.info("3. Run: docker-compose up fin-ed")
            logger.info("4. Test: curl http://localhost:8003/api/fin-ed/health")
        else:
            logger.error("❌ Model verification failed")
            sys.exit(1)
    
    logger.info("\n🎉 Done!")


if __name__ == "__main__":
    main()
