FROM python:3.11-slim

WORKDIR /app

# Install system dependencies including:
# - tesseract-ocr + Vietnamese language for OCR
# - poppler-utils for PDF processing
# - curl for health checks
# - build-essential for native Python extensions
# - libgl1 for OpenCV/image processing (replaces deprecated libgl1-mesa-glx)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    tesseract-ocr \
    tesseract-ocr-vie \
    poppler-utils \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies (CPU-only PyTorch for faster builds)
COPY requirements-cpu.txt .
RUN pip install --no-cache-dir -r requirements-cpu.txt

# Create directories for data persistence
RUN mkdir -p /app/data /app/uploads /app/chroma_db /app/models

COPY . .

# Set PYTHONPATH and TESSDATA_PREFIX
ENV PYTHONPATH=/app
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata

# Expose port
EXPOSE 8003

# Health check with extended start period for model loading
HEALTHCHECK --interval=30s --timeout=30s --start-period=120s --retries=5 \
    CMD curl -f http://localhost:8003/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]