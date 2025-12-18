"""
OCR engine for processing scanned documents.
"""

import logging
import time
from abc import ABC, abstractmethod
from typing import Optional
from pathlib import Path
import tempfile

try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("pytesseract or PIL not available. OCR will be disabled.")

from .models import OcrResult

logger = logging.getLogger(__name__)


class OcrEngine(ABC):
    """Abstract OCR engine interface"""
    
    @abstractmethod
    def extract_text(
        self,
        image_path: str,
        language: str = 'vie',
        timeout: Optional[int] = None
    ) -> OcrResult:
        """
        Extract text from image using OCR.
        
        Args:
            image_path: Path to image file
            language: OCR language code (default: Vietnamese)
            timeout: Timeout in seconds
        
        Returns:
            OcrResult with text and confidence
        """
        pass
    
    @abstractmethod
    def extract_text_from_pdf_page(
        self,
        pdf_doc,
        page_num: int,
        language: str = 'vie',
        timeout: Optional[int] = None
    ) -> OcrResult:
        """
        Extract text from PDF page using OCR.
        
        Args:
            pdf_doc: PyMuPDF document object
            page_num: Page number (0-indexed)
            language: OCR language code
            timeout: Timeout in seconds
        
        Returns:
            OcrResult with text and confidence
        """
        pass


class TesseractOcrEngine(OcrEngine):
    """Tesseract OCR implementation"""
    
    def __init__(
        self,
        tesseract_cmd: Optional[str] = None,
        default_language: str = 'vie',
        default_config: str = '--psm 1 --oem 3'
    ):
        """
        Initialize Tesseract OCR engine.
        
        Args:
            tesseract_cmd: Path to tesseract executable (auto-detect if None)
            default_language: Default OCR language
            default_config: Tesseract config string
        """
        if not TESSERACT_AVAILABLE:
            raise RuntimeError("pytesseract and PIL are required for OCR")
        
        self.default_language = default_language
        self.default_config = default_config
        
        # Set tesseract command path if provided
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        
        # Verify tesseract is available
        try:
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract OCR initialized: version {version}")
        except Exception as e:
            logger.error(f"Failed to initialize Tesseract: {e}")
            raise RuntimeError(f"Tesseract not available: {e}")
    
    def extract_text(
        self,
        image_path: str,
        language: str = None,
        timeout: Optional[int] = 30
    ) -> OcrResult:
        """
        Extract text from image file.
        
        Args:
            image_path: Path to image file
            language: OCR language (uses default if None)
            timeout: Timeout in seconds
        
        Returns:
            OcrResult
        """
        start_time = time.time()
        
        if language is None:
            language = self.default_language
        
        try:
            # Open image
            image = Image.open(image_path)
            
            # Run OCR
            text = pytesseract.image_to_string(
                image,
                lang=language,
                config=self.default_config,
                timeout=timeout
            )
            
            # Get detailed data for confidence
            try:
                data = pytesseract.image_to_data(
                    image,
                    lang=language,
                    config=self.default_config,
                    output_type=pytesseract.Output.DICT,
                    timeout=timeout
                )
                
                # Calculate average confidence
                confidences = [
                    float(conf) for conf in data.get('conf', [])
                    if conf != -1 and str(conf).strip() and conf != ''
                ]
                avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
                
            except Exception as e:
                logger.warning(f"Failed to get OCR confidence: {e}")
                avg_confidence = 0.0
                confidences = []
            
            processing_time = time.time() - start_time
            
            return OcrResult(
                text=text.strip(),
                confidence=avg_confidence,
                processing_time=processing_time,
                success=True,
                word_confidences=confidences
            )
        
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"OCR failed for {image_path}: {e}")
            
            return OcrResult(
                text="",
                confidence=0.0,
                processing_time=processing_time,
                error=str(e),
                success=False
            )
    
    def extract_text_from_pdf_page(
        self,
        pdf_doc,
        page_num: int,
        language: str = None,
        timeout: Optional[int] = 30
    ) -> OcrResult:
        """
        Extract text from PDF page using OCR.
        
        Args:
            pdf_doc: PyMuPDF (fitz) document object
            page_num: Page number (0-indexed)
            language: OCR language
            timeout: Timeout in seconds
        
        Returns:
            OcrResult
        """
        start_time = time.time()
        
        if language is None:
            language = self.default_language
        
        try:
            # Get page
            page = pdf_doc[page_num]
            
            # Render page to image (high DPI for better OCR)
            pix = page.get_pixmap(dpi=300)
            
            # Save to temporary file
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
                pix.save(tmp_path)
            
            try:
                # Run OCR on image
                result = self.extract_text(tmp_path, language, timeout)
                return result
            
            finally:
                # Clean up temp file
                try:
                    Path(tmp_path).unlink()
                except Exception:
                    pass
        
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"OCR failed for PDF page {page_num}: {e}")
            
            return OcrResult(
                text="",
                confidence=0.0,
                processing_time=processing_time,
                error=str(e),
                success=False
            )


class PaddleOcrEngine(OcrEngine):
    """PaddleOCR implementation for better Vietnamese and table support"""
    
    def __init__(
        self,
        lang: str = 'vi',
        use_gpu: bool = False,
        **kwargs
    ):
        """
        Initialize PaddleOCR engine.
        
        Args:
            lang: OCR language code
            use_gpu: Whether to use GPU acceleration
        """
        try:
            from paddleocr import PaddleOCR
        except ImportError:
            raise RuntimeError(
                "paddleocr is required for PaddleOcrEngine. "
                "Install with: pip install paddleocr"
            )
        
        self.lang = lang
        self.use_gpu = use_gpu
        
        # Initialize PaddleOCR
        self.ocr = PaddleOCR(
            lang=lang,
            use_gpu=use_gpu,
            show_log=False,
            **kwargs
        )
        logger.info(f"PaddleOCR initialized: lang={lang}, gpu={use_gpu}")
    
    def extract_text(
        self,
        image_path: str,
        language: str = None,
        timeout: Optional[int] = None
    ) -> OcrResult:
        """Extract text from image using PaddleOCR"""
        start_time = time.time()
        
        try:
            result = self.ocr.ocr(image_path, cls=True)
            
            if not result or not result[0]:
                return OcrResult(
                    text="",
                    confidence=0.0,
                    processing_time=time.time() - start_time,
                    success=True
                )
            
            # Extract text and confidence
            texts = []
            confidences = []
            
            for line in result[0]:
                if line and len(line) >= 2:
                    text_info = line[1]
                    if isinstance(text_info, tuple) and len(text_info) >= 2:
                        texts.append(text_info[0])
                        confidences.append(text_info[1] * 100)  # Convert to 0-100
            
            full_text = "\n".join(texts)
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            
            return OcrResult(
                text=full_text,
                confidence=avg_confidence,
                processing_time=time.time() - start_time,
                success=True,
                word_confidences=confidences
            )
        
        except Exception as e:
            logger.error(f"PaddleOCR failed for {image_path}: {e}")
            return OcrResult(
                text="",
                confidence=0.0,
                processing_time=time.time() - start_time,
                error=str(e),
                success=False
            )
    
    def extract_text_from_pdf_page(
        self,
        pdf_doc,
        page_num: int,
        language: str = None,
        timeout: Optional[int] = None
    ) -> OcrResult:
        """Extract text from PDF page using PaddleOCR"""
        start_time = time.time()
        
        try:
            page = pdf_doc[page_num]
            pix = page.get_pixmap(dpi=300)
            
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
                pix.save(tmp_path)
            
            try:
                result = self.extract_text(tmp_path, language, timeout)
                return result
            finally:
                try:
                    Path(tmp_path).unlink()
                except Exception:
                    pass
        
        except Exception as e:
            logger.error(f"PaddleOCR failed for PDF page {page_num}: {e}")
            return OcrResult(
                text="",
                confidence=0.0,
                processing_time=time.time() - start_time,
                error=str(e),
                success=False
            )


def create_ocr_engine(engine_type: str = 'tesseract', **kwargs) -> Optional[OcrEngine]:
    """
    Factory function to create OCR engine.
    
    Args:
        engine_type: Type of OCR engine ('tesseract', 'paddle', 'none')
        **kwargs: Engine-specific configuration
    
    Returns:
        OcrEngine instance
        
    Raises:
        ValueError: If engine_type is unknown
        RuntimeError: If engine dependencies are not installed
    """
    engine_type = engine_type.lower()
    
    if engine_type == 'tesseract':
        return TesseractOcrEngine(**kwargs)
    elif engine_type == 'paddle':
        return PaddleOcrEngine(**kwargs)
    elif engine_type == 'none':
        return None
    else:
        raise ValueError(
            f"Unknown OCR engine type: {engine_type}. "
            f"Supported: 'tesseract', 'paddle', 'none'"
        )
