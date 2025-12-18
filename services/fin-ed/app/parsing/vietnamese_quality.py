"""
Vietnamese text quality analysis for page classification.
"""

import re
import unicodedata
from typing import Set, List
from pathlib import Path
import logging

from .models import PageMetrics, PageClassifierConfig

logger = logging.getLogger(__name__)


# Vietnamese accented characters
VIETNAMESE_ACCENTED = set(
    'áàảãạăắằẳẵặâấầẩẫậ'
    'éèẻẽẹêếềểễệ'
    'íìỉĩị'
    'óòỏõọôốồổỗộơớờởỡợ'
    'úùủũụưứừửữự'
    'ýỳỷỹỵ'
    'ÁÀẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬ'
    'ÉÈẺẼẸÊẾỀỂỄỆ'
    'ÍÌỈĨỊ'
    'ÓÒỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢ'
    'ÚÙỦŨỤƯỨỪỬỮỰ'
    'ÝỲỶỸỴ'
    'đĐ'
)


# Weird characters that indicate OCR errors or garbage
WEIRD_CHARS = set(
    '�□■▪●◆★☆♦♥♣♠'  # Replacement/box chars
    '™®©§¶†‡'  # Special symbols
    '¡¿'  # Inverted punctuation
    '←→↑↓↔'  # Arrows
    '∀∃∄∅∆∇∈∉'  # Math symbols
    '░▒▓█'  # Block chars
)


# Load Vietnamese dictionary (lazy loading)
_VIETNAMESE_DICT: Set[str] = set()
_DICT_LOADED = False


def load_vietnamese_dictionary(dict_path: str = None) -> Set[str]:
    """
    Load Vietnamese dictionary from file.
    
    Args:
        dict_path: Path to dictionary file (one word per line)
    
    Returns:
        Set of Vietnamese words
    """
    global _VIETNAMESE_DICT, _DICT_LOADED
    
    if _DICT_LOADED and _VIETNAMESE_DICT:
        return _VIETNAMESE_DICT
    
    # Try to load from file
    if dict_path and Path(dict_path).exists():
        try:
            with open(dict_path, 'r', encoding='utf-8') as f:
                _VIETNAMESE_DICT = set(line.strip().lower() for line in f if line.strip())
            logger.info(f"Loaded {len(_VIETNAMESE_DICT)} Vietnamese words from {dict_path}")
            _DICT_LOADED = True
            return _VIETNAMESE_DICT
        except Exception as e:
            logger.warning(f"Failed to load dictionary from {dict_path}: {e}")
    
    # Fallback: Use common Vietnamese words
    _VIETNAMESE_DICT = get_default_vietnamese_words()
    _DICT_LOADED = True
    logger.info(f"Using default Vietnamese dictionary ({len(_VIETNAMESE_DICT)} words)")
    return _VIETNAMESE_DICT


def get_default_vietnamese_words() -> Set[str]:
    """
    Get default set of common Vietnamese words.
    This is a fallback if no dictionary file is provided.
    """
    common_words = """
    và của có trong được cho là các với theo từ này những
    người như một khi về ra còn để để sau vào thì đã nhiều
    lại được tại nếu giữa đến năm lên qua do vì nhưng làm
    trên rất nên trước phải đó nói được kể cũng những vào
    
    tài chính tiền ngân hàng đầu tư thu nhập chi phí lợi nhuận
    kế toán thuế doanh nghiệp công ty kinh doanh thị trường
    tăng trưởng phát triển chiến lược kế hoạch ngân sách
    tín dụng nợ vay lãi suất trái phiếu cổ phiếu chứng khoán
    rủi ro bảo hiểm tài sản vốn dự án báo cáo tài chính
    
    việt nam hà nội thành phố sài gòn đà nẵng hải phòng
    chính phủ nhà nước luật pháp quy định chính sách
    giáo dục đào tạo trường học sinh viên học sinh
    sức khỏe bệnh viện bác sĩ y tế chăm sóc
    công nghệ thông tin internet mạng phần mềm ứng dụng
    
    một hai ba bốn năm sáu bảy tám chín mười
    trăm nghìn triệu tỷ phần trăm phần tư phần ba
    ngày tháng năm tuần quý kỳ thời gian giai đoạn
    cao thấp lớn nhỏ tốt xấu mới cũ đầy đủ thiếu
    """.split()
    
    return set(w.lower() for w in common_words if w.strip())


def is_accented(char: str) -> bool:
    """Check if character is Vietnamese accented"""
    return char in VIETNAMESE_ACCENTED


def is_weird(char: str) -> bool:
    """Check if character is weird/garbage"""
    if char in WEIRD_CHARS:
        return True
    
    # Check for control characters (except common whitespace)
    category = unicodedata.category(char)
    if category.startswith('C') and char not in '\n\r\t':
        return True
    
    return False


def is_ascii(char: str) -> bool:
    """Check if character is pure ASCII"""
    return ord(char) < 128


def is_unicode_jump(prev_char: str, curr_char: str) -> bool:
    """
    Detect large Unicode jumps that indicate OCR artifacts.
    
    OCR often produces random Unicode characters from different blocks.
    """
    if not prev_char or not curr_char:
        return False
    
    # Ignore whitespace
    if curr_char.isspace() or prev_char.isspace():
        return False
    
    # Check for large Unicode code point jump
    prev_code = ord(prev_char)
    curr_code = ord(curr_char)
    jump = abs(curr_code - prev_code)
    
    # Jump > 1000 is suspicious (e.g., Latin -> Greek -> Cyrillic)
    # But allow Vietnamese range (U+0000 to U+1EF1)
    if jump > 1000 and not (prev_code < 0x2000 and curr_code < 0x2000):
        return True
    
    return False


def dictionary_hits(text: str, dictionary: Set[str] = None) -> int:
    """
    Count words that exist in Vietnamese dictionary.
    
    Args:
        text: Text to analyze
        dictionary: Vietnamese word set (loads default if None)
    
    Returns:
        Number of dictionary hits
    """
    if dictionary is None:
        dictionary = load_vietnamese_dictionary()
    
    if not dictionary:
        return 0
    
    # Extract words (alphanumeric sequences)
    words = re.findall(r'[\w]+', text.lower())
    
    hits = sum(1 for word in words if word in dictionary)
    return hits


def compute_vietnamese_metrics(text: str, dictionary: Set[str] = None) -> PageMetrics:
    """
    Compute Vietnamese text quality metrics.
    
    Args:
        text: Text to analyze
        dictionary: Vietnamese word set (optional)
    
    Returns:
        PageMetrics with computed ratios and scores
    """
    if not text:
        return PageMetrics()
    
    total_chars = len(text)
    accented_chars = sum(1 for c in text if is_accented(c))
    weird_chars = sum(1 for c in text if is_weird(c))
    ascii_chars = sum(1 for c in text if is_ascii(c))
    
    # Count Unicode jumps
    jump_count = 0
    prev_char = ''
    for char in text:
        if is_unicode_jump(prev_char, char):
            jump_count += 1
        prev_char = char
    
    # Count words and dictionary hits
    words = re.findall(r'[\w]+', text.lower())
    total_words = len(words)
    dict_hit_count = dictionary_hits(text, dictionary)
    
    return PageMetrics(
        total_chars=total_chars,
        total_words=total_words,
        accented_chars=accented_chars,
        weird_chars=weird_chars,
        ascii_chars=ascii_chars,
        jump_count=jump_count,
        dict_hits=dict_hit_count
    )


def eval_text_layer_quality(
    text: str,
    config: PageClassifierConfig = None,
    dictionary: Set[str] = None
) -> tuple[PageMetrics, bool]:
    """
    Evaluate Vietnamese text layer quality using FINAL RULE SET v1.0.
    
    Algorithm:
    1. Compute character metrics (accent, weird, ASCII ratios)
    2. Compute dictionary hit ratio and Unicode jump ratio
    3. Apply HARD FAIL rules - if any trigger, return BAD
    4. Apply HARD PASS rules - if all pass + sufficient chars, return GOOD
    5. For borderline cases, compute weighted quality score
    
    Thresholds (from config, defaults shown):
    - accent_ratio >= 2% (min_accent_ratio = 0.02)
    - dict_hit_ratio >= 15% (min_dict_hit_ratio = 0.15)
    - weird_ratio <= 15% (max_weird_ratio = 0.15)
    - ascii_ratio <= 95% (max_ascii_ratio = 0.95)
    - jump_ratio <= 8% (max_jump_ratio = 0.08)
    
    Args:
        text: Text to evaluate
        config: Classification config with thresholds
        dictionary: Vietnamese word set
    
    Returns:
        Tuple of (PageMetrics, is_good_quality)
    """
    if config is None:
        config = PageClassifierConfig()
    
    # Compute metrics
    metrics = compute_vietnamese_metrics(text, dictionary)
    
    # Handle empty or very short text
    if metrics.total_chars == 0:
        metrics.quality_score = 0.0
        metrics.is_good = False
        metrics.is_bad = True
        return metrics, False
    
    # Convert percentages to ratios for comparison (config uses percentages 0-100)
    # Our metrics are already in percentage form from __post_init__
    accent_ratio = metrics.accent_ratio  # percentage 0-100
    dict_hit_ratio = metrics.dict_hit_ratio  # percentage 0-100
    weird_ratio = metrics.weird_ratio  # percentage 0-100
    ascii_ratio = metrics.ascii_ratio  # percentage 0-100
    jump_ratio = metrics.jump_ratio  # percentage 0-100
    
    # ========================================
    # HARD FAIL RULES - Any of these = BAD
    # ========================================
    # Rule: (accent < 2% AND dict_hit < 15%) OR weird > 15% OR jump > 8% OR ascii > 95%
    hard_fail = (
        (accent_ratio < config.accent_ratio_min and dict_hit_ratio < config.dict_hit_ratio_min) or
        weird_ratio > config.weird_ratio_max or
        jump_ratio > config.jump_ratio_max or
        ascii_ratio > config.ascii_ratio_max
    )
    
    if hard_fail:
        metrics.quality_score = _compute_borderline_score(metrics, config)
        metrics.is_good = False
        metrics.is_bad = True
        logger.debug(
            f"HARD FAIL: accent={accent_ratio:.1f}%, dict={dict_hit_ratio:.1f}%, "
            f"weird={weird_ratio:.1f}%, jump={jump_ratio:.1f}%, ascii={ascii_ratio:.1f}%"
        )
        return metrics, False
    
    # ========================================
    # HARD PASS RULES - All must pass + sufficient chars
    # ========================================
    # Stricter thresholds for definite GOOD quality
    hard_pass = (
        accent_ratio >= config.accent_ratio_min and
        dict_hit_ratio >= config.dict_hit_ratio_min and
        weird_ratio <= config.weird_ratio_max * 0.5 and  # Stricter: <= 7.5% instead of 15%
        jump_ratio <= config.jump_ratio_max * 0.5 and    # Stricter: <= 4% instead of 8%
        ascii_ratio <= config.ascii_ratio_max - 5        # Stricter: <= 90% instead of 95%
    )
    
    # Text must be long enough to be confident
    min_chars_for_pass = max(30, config.min_chars_for_text_layer)
    
    if hard_pass and metrics.total_chars >= min_chars_for_pass:
        metrics.quality_score = _compute_borderline_score(metrics, config)
        metrics.is_good = True
        metrics.is_bad = False
        logger.debug(
            f"HARD PASS: accent={accent_ratio:.1f}%, dict={dict_hit_ratio:.1f}%, "
            f"weird={weird_ratio:.1f}%, jump={jump_ratio:.1f}%, ascii={ascii_ratio:.1f}%"
        )
        return metrics, True
    
    # ========================================
    # BORDERLINE - Use weighted scoring
    # ========================================
    quality_score = _compute_borderline_score(metrics, config)
    metrics.quality_score = quality_score
    
    # Determine good/bad based on score thresholds
    is_good = quality_score >= config.quality_score_good
    metrics.is_good = is_good
    metrics.is_bad = quality_score <= config.quality_score_bad
    
    logger.debug(
        f"BORDERLINE: score={quality_score:.1f}, is_good={is_good}, "
        f"accent={accent_ratio:.1f}%, dict={dict_hit_ratio:.1f}%"
    )
    
    return metrics, is_good


def _compute_borderline_score(metrics: PageMetrics, config: PageClassifierConfig) -> float:
    """
    Compute weighted quality score for borderline cases.
    
    Formula (weights from config):
    - dict_hit: 35%
    - accent: 30%
    - weird: 20% (inverted - lower is better)
    - ascii: 15% (inverted - lower is better for Vietnamese)
    
    Each component is normalized to [0, 1] then weighted.
    Final score is scaled to [0, 100].
    
    Args:
        metrics: PageMetrics with raw ratios
        config: Configuration with weights and thresholds
    
    Returns:
        Quality score (0-100)
    """
    # Normalize each metric to [0, 1]
    # For positive metrics (higher is better): value / target
    # For negative metrics (lower is better): 1 - (value / max_allowed)
    
    # Dictionary hit: target = min_dict_hit_ratio, normalize to that
    # If dict_hit_ratio >= min threshold, score = 1.0
    dict_target = max(config.dict_hit_ratio_min, 1.0)
    dict_score = min(metrics.dict_hit_ratio / dict_target, 1.0) if dict_target > 0 else 0.0
    
    # Accent: target = min_accent_ratio
    accent_target = max(config.accent_ratio_min, 0.1)
    accent_score = min(metrics.accent_ratio / accent_target, 1.0) if accent_target > 0 else 0.0
    
    # Weird: inverted, target = 0%, max = weird_ratio_max
    weird_max = max(config.weird_ratio_max, 1.0)
    weird_score = max(0.0, 1.0 - (metrics.weird_ratio / weird_max))
    
    # ASCII: inverted for Vietnamese text (high ASCII = missing accents)
    # Normalize: penalize when > 70%, full penalty at > 95%
    ascii_penalty_start = 70.0
    ascii_max = config.ascii_ratio_max
    if metrics.ascii_ratio <= ascii_penalty_start:
        ascii_score = 1.0
    elif metrics.ascii_ratio >= ascii_max:
        ascii_score = 0.0
    else:
        ascii_score = 1.0 - (metrics.ascii_ratio - ascii_penalty_start) / (ascii_max - ascii_penalty_start)
    
    # Jump ratio: inverted, same as weird
    jump_max = max(config.jump_ratio_max, 1.0)
    jump_score = max(0.0, 1.0 - (metrics.jump_ratio / jump_max))
    
    # Weighted combination (using config weights, default: dict=0.35, accent=0.30, weird=0.20, ascii=0.15)
    # Note: jump_ratio is extra check, we incorporate it into weird weight
    weighted_score = (
        config.weight_dict_hit * dict_score +
        config.weight_accent * accent_score +
        config.weight_weird * (weird_score * 0.6 + jump_score * 0.4) +  # Split weird weight with jump
        config.weight_ascii * ascii_score
    )
    
    # Scale to 0-100
    quality_score = weighted_score * 100.0
    
    return max(0.0, min(100.0, quality_score))
