"""
Page classifier for document parsing.
Classifies pages as native/scan based on image coverage and text quality.
"""

import logging
from typing import Optional

from .models import (
    PageClassification,
    PageMetrics,
    PageClassifierConfig,
    ParsedPage
)
from .vietnamese_quality import eval_text_layer_quality

logger = logging.getLogger(__name__)


class PageClassifier:
    """
    Classifies document pages based on image coverage and Vietnamese text quality.
    
    Classification logic:
    1. NATIVE: Low image coverage (<20%) + has text layer
    2. SCAN_ONLY: High image coverage (>80%) + no/minimal text layer
    3. SCAN_GOOD_TEXT: High image coverage + good Vietnamese text
    4. SCAN_BAD_TEXT: High image coverage + poor Vietnamese text
    5. AMBIGUOUS: Cannot determine clearly
    """
    
    def __init__(self, config: PageClassifierConfig = None):
        """
        Initialize classifier with configuration.
        
        Args:
            config: Classification config (uses defaults if None)
        """
        self.config = config or PageClassifierConfig()
    
    def classify(self, page: ParsedPage, vietnamese_dict: set = None) -> PageClassification:
        """
        Classify page using FINAL RULE SET v1.0.
        
        Step 1: No text layer / too few chars
        Step 2: Native detection (low image coverage + text layer)  
        Step 3: Scan detection (high image coverage)
        Step 4: Middle zone (20-80% image coverage)
        """
        cfg = self.config
        
        # ----- Step 1: No text layer / too few chars -----
        has_meaningful_text = page.has_text_layer and page.total_chars >= cfg.min_chars_for_text_layer
        
        if not has_meaningful_text:
            if page.image_coverage >= cfg.image_coverage_scan_threshold:
                page.classification = PageClassification.SCAN_ONLY
                return PageClassification.SCAN_ONLY
            if page.image_coverage <= cfg.image_coverage_native_threshold:
                # Native but parser couldn't extract - ambiguous
                page.classification = PageClassification.AMBIGUOUS
                return PageClassification.AMBIGUOUS
            page.classification = PageClassification.AMBIGUOUS
            return PageClassification.AMBIGUOUS
        
        # From here, we have meaningful text layer
        
        # ----- Step 2: Native detection (low image coverage + text layer) -----
        if page.image_coverage <= cfg.image_coverage_native_threshold:
            # Native but verify text quality isn't garbage
            quality = self._evaluate_quality(page.text, vietnamese_dict)
            page.metrics = quality
            if quality.quality_score < cfg.quality_score_bad:
                page.classification = PageClassification.AMBIGUOUS
                return PageClassification.AMBIGUOUS
            page.classification = PageClassification.NATIVE
            return PageClassification.NATIVE
        
        # ----- Step 3: Scan detection (high image coverage >= 80%) -----
        if page.image_coverage >= cfg.image_coverage_scan_threshold:
            quality = self._evaluate_quality(page.text, vietnamese_dict)
            page.metrics = quality
            
            if quality.is_good:
                page.classification = PageClassification.SCAN_GOOD_TEXT
                return PageClassification.SCAN_GOOD_TEXT
            if quality.is_bad:
                page.classification = PageClassification.SCAN_BAD_TEXT
                return PageClassification.SCAN_BAD_TEXT
            # Borderline quality
            page.classification = PageClassification.AMBIGUOUS
            return PageClassification.AMBIGUOUS
        
        # ----- Step 4: Middle zone (20-80% image coverage) -----
        quality = self._evaluate_quality(page.text, vietnamese_dict)
        page.metrics = quality
        
        if quality.is_good:
            # Good text in middle zone - treat as native with images
            if page.image_coverage >= 0.5:
                page.classification = PageClassification.SCAN_GOOD_TEXT
            else:
                page.classification = PageClassification.NATIVE
            return page.classification
        
        if quality.is_bad:
            if page.image_coverage >= 0.5:
                page.classification = PageClassification.SCAN_BAD_TEXT
            else:
                page.classification = PageClassification.AMBIGUOUS
            return page.classification
        
        page.classification = PageClassification.AMBIGUOUS
        return PageClassification.AMBIGUOUS
    
    def _evaluate_quality(self, text: str, vietnamese_dict: set = None) -> PageMetrics:
        """Evaluate text quality and return metrics with is_good/is_bad flags."""
        metrics, is_good = eval_text_layer_quality(text, self.config, vietnamese_dict)
        
        # Add convenience flags
        metrics.is_good = is_good
        metrics.is_bad = metrics.quality_score <= self.config.quality_score_bad
        return metrics
    
    def classify_batch(self, pages: list[ParsedPage], vietnamese_dict: set = None) -> dict:
        """
        Classify multiple pages and return summary.
        
        Args:
            pages: List of ParsedPage objects
            vietnamese_dict: Vietnamese dictionary
        
        Returns:
            Dict with classification counts
        """
        summary = {
            PageClassification.NATIVE: 0,
            PageClassification.SCAN_ONLY: 0,
            PageClassification.SCAN_GOOD_TEXT: 0,
            PageClassification.SCAN_BAD_TEXT: 0,
            PageClassification.AMBIGUOUS: 0
        }
        
        for page in pages:
            classification = self.classify(page, vietnamese_dict)
            summary[classification] += 1
        
        logger.info(f"Classified {len(pages)} pages: {summary}")
        return summary
