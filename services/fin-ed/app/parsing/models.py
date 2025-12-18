"""
Data models for document parsing and page classification.
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


class PageClassification(str, Enum):
    """Page classification categories based on content analysis"""
    NATIVE = "native"  # Digital text layer, good quality
    SCAN_ONLY = "scan_only"  # Image-only, no text layer
    SCAN_GOOD_TEXT = "scan_good_text"  # Scanned with good Vietnamese text
    SCAN_BAD_TEXT = "scan_bad_text"  # Scanned with poor Vietnamese text
    AMBIGUOUS = "ambiguous"  # Cannot determine clearly


@dataclass
class PageMetrics:
    """Vietnamese text quality metrics for page classification"""
    
    # Character composition metrics
    accent_ratio: float = 0.0  # Ratio of Vietnamese accented chars
    dict_hit_ratio: float = 0.0  # Ratio of words in Vietnamese dictionary
    weird_ratio: float = 0.0  # Ratio of weird/garbage characters
    ascii_ratio: float = 0.0  # Ratio of ASCII characters
    jump_ratio: float = 0.0  # Ratio of Unicode jumps (OCR artifacts)
    
    # Text quality indicators
    total_chars: int = 0
    total_words: int = 0
    dict_hits: int = 0
    accented_chars: int = 0
    weird_chars: int = 0
    ascii_chars: int = 0
    jump_count: int = 0
    
    # Computed score
    quality_score: float = 0.0  # Weighted score (0-100)
    
    # Quality flags (set by classifier)
    is_good: bool = False
    is_bad: bool = False
    
    def __post_init__(self):
        """Compute ratios and quality score"""
        if self.total_chars > 0:
            self.accent_ratio = (self.accented_chars / self.total_chars) * 100
            self.weird_ratio = (self.weird_chars / self.total_chars) * 100
            self.ascii_ratio = (self.ascii_chars / self.total_chars) * 100
            self.jump_ratio = (self.jump_count / self.total_chars) * 100
        
        if self.total_words > 0:
            self.dict_hit_ratio = (self.dict_hits / self.total_words) * 100
        
        # Quality score: weighted combination
        # dict_hit: 35%, accent: 30%, weird: 20% (inverted), ASCII: 15% (inverted)
        self.quality_score = (
            (self.dict_hit_ratio * 0.35) +
            (self.accent_ratio * 0.30) +
            (max(0, 100 - self.weird_ratio) * 0.20) +
            (max(0, 100 - self.ascii_ratio) * 0.15)
        )


@dataclass
class PageClassifierConfig:
    """Configuration for page classification thresholds"""
    
    # Image coverage thresholds
    image_coverage_scan_threshold: float = 0.80  # 80%+ = likely scan
    image_coverage_native_threshold: float = 0.20  # <20% = likely native
    
    # Vietnamese quality thresholds
    accent_ratio_min: float = 2.0  # 2%+ accented chars
    dict_hit_ratio_min: float = 15.0  # 15%+ dictionary hits
    weird_ratio_max: float = 15.0  # <15% weird chars
    ascii_ratio_max: float = 95.0  # <95% ASCII
    jump_ratio_max: float = 8.0  # <8% Unicode jumps
    
    # Quality score thresholds
    quality_score_good: float = 60.0  # 60+ = good quality
    quality_score_bad: float = 30.0  # <30 = bad quality
    
    # Text layer requirements
    min_chars_for_text_layer: int = 20  # Minimum chars to consider text layer
    
    # Weights for quality score (sum to 1.0)
    weight_dict_hit: float = 0.35
    weight_accent: float = 0.30
    weight_weird: float = 0.20
    weight_ascii: float = 0.15


@dataclass
class DoclingConfig:
    """Configuration for Docling PDF parser with local models"""
    
    # Path to local models (default: models/docling-full)
    artifacts_path: Optional[str] = None
    
    # Enable OCR within Docling (uses RapidOCR)
    do_ocr: bool = False
    
    # Enable table structure detection (TableFormer)
    do_table_structure: bool = True
    
    # Table mode: 'accurate' (slower) or 'fast'
    table_mode: str = "accurate"
    
    # Generate picture images for export
    generate_images: bool = False
    
    # Image scale for extraction
    images_scale: float = 2.0


@dataclass
class ParsingConfig:
    """Configuration for document parsing pipeline"""
    
    # PDF backend: 'auto' | 'docling' | 'pymupdf'
    pdf_backend: str = "auto"
    
    # Docling-specific configuration
    docling_config: Optional[DoclingConfig] = None
    
    # OCR engine: 'none' | 'tesseract' | 'paddle'
    ocr_engine_type: str = "tesseract"
    
    # OCR confidence threshold (0-100)
    ocr_min_confidence: float = 40.0
    
    # Page classifications that trigger OCR
    apply_ocr_for_scan_only: bool = True
    apply_ocr_for_scan_bad_text: bool = True
    apply_ocr_for_ambiguous: bool = True
    
    # Tesseract configuration
    tesseract_cmd: Optional[str] = None
    tesseract_lang: str = "vie"
    
    # PaddleOCR configuration (for future use)
    paddle_lang: str = "vi"
    paddle_use_gpu: bool = False
    
    def __post_init__(self):
        """Initialize default DoclingConfig if not provided"""
        if self.docling_config is None:
            self.docling_config = DoclingConfig()
    
    def should_apply_ocr(self, classification: "PageClassification") -> bool:
        """Check if OCR should be applied for given classification"""
        if classification == PageClassification.SCAN_ONLY:
            return self.apply_ocr_for_scan_only
        if classification == PageClassification.SCAN_BAD_TEXT:
            return self.apply_ocr_for_scan_bad_text
        if classification == PageClassification.AMBIGUOUS:
            return self.apply_ocr_for_ambiguous
        return False


@dataclass
class ParsedPage:
    """Parsed page with classification and content"""
    page_number: int
    text: str
    
    # Classification
    classification: Optional[PageClassification] = None
    metrics: Optional[PageMetrics] = None
    
    # Layout information
    image_coverage: float = 0.0  # Fraction of page covered by images
    has_text_layer: bool = False
    total_chars: int = 0
    
    # OCR results (if applied)
    ocr_text: Optional[str] = None
    ocr_confidence: Optional[float] = None
    ocr_applied: bool = False
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def get_final_text(self, ocr_min_confidence: float = 40.0) -> str:
        """
        Get final text with intelligent OCR vs native selection.
        
        Args:
            ocr_min_confidence: Minimum OCR confidence to prefer OCR text
            
        Returns:
            Best available text based on classification and confidence
        """
        # No OCR applied or failed
        if not self.ocr_applied or not self.ocr_text:
            return self.text or ""
        
        # Strong scan indicators -> OCR is primary
        if self.classification in (
            PageClassification.SCAN_ONLY,
            PageClassification.SCAN_BAD_TEXT,
        ):
            return self.ocr_text or self.text or ""
        
        # Ambiguous / scan-good-text: pick best based on confidence
        ocr_conf = self.ocr_confidence or 0.0
        if ocr_conf >= ocr_min_confidence:
            return self.ocr_text or self.text or ""
        
        return self.text or self.ocr_text or ""
    
    @property
    def final_text(self) -> str:
        """Get final text (backward compatible property)"""
        return self.get_final_text()


@dataclass
class OcrResult:
    """OCR processing result"""
    text: str
    confidence: float  # 0-100
    processing_time: float  # seconds
    error: Optional[str] = None
    success: bool = True
    
    # Per-word confidence (if available)
    word_confidences: List[float] = field(default_factory=list)


@dataclass
class DocumentParseResult:
    """Complete document parse result"""
    
    # Document metadata
    file_path: str
    file_type: str  # pdf, docx, txt, csv, xlsx
    total_pages: int
    
    # Pages
    pages: List[ParsedPage]
    
    # Combined text
    full_text: str = ""
    
    # Processing stats
    processing_time: float = 0.0
    ocr_pages_count: int = 0
    
    # Classification summary
    classification_summary: Dict[PageClassification, int] = field(default_factory=dict)
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Compute derived fields"""
        # Combine all page text
        if not self.full_text and self.pages:
            self.full_text = "\n\n".join(
                page.final_text for page in self.pages if page.final_text
            )
        
        # Count classifications
        if not self.classification_summary and self.pages:
            for page in self.pages:
                if page.classification:
                    self.classification_summary[page.classification] = \
                        self.classification_summary.get(page.classification, 0) + 1
        
        # Count OCR pages
        if not self.ocr_pages_count:
            self.ocr_pages_count = sum(1 for p in self.pages if p.ocr_applied)
