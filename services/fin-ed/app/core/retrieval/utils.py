import hashlib
import re
import unicodedata
from typing import List
import logging

logger = logging.getLogger(__name__)


def compute_text_hash(text: str) -> str:
    """
    Compute SHA256 hash for text deduplication.
    
    Args:
        text: Input text to hash
        
    Returns:
        Hexadecimal hash string
    """
    normalized = text.strip().lower()
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def clean_vietnamese_text(text: str) -> str:
    """
    Normalize Vietnamese text: diacritics, whitespace, punctuation.
    
    Args:
        text: Raw Vietnamese text
        
    Returns:
        Cleaned text
    """
    if not text:
        return ""
    
    # Normalize Unicode (combine diacritics)
    text = unicodedata.normalize('NFC', text)
    
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove zero-width characters
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', text)
    
    # Normalize quotes and dashes
    text = text.replace('"', '"').replace('"', '"')
    text = text.replace(''', "'").replace(''', "'")
    text = text.replace('–', '-').replace('—', '-')
    
    # Remove control characters except newlines and tabs
    text = ''.join(char for char in text if unicodedata.category(char)[0] != 'C' or char in '\n\t')
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def split_vietnamese_sentences(text: str) -> List[str]:
    """
    Split Vietnamese text into sentences, handling abbreviations and edge cases.
    
    Args:
        text: Input Vietnamese text
        
    Returns:
        List of sentence strings
    """
    if not text:
        return []
    
    # Common Vietnamese abbreviations that shouldn't trigger splits
    abbreviations = [
        'TS.', 'PGS.', 'GS.', 'ThS.', 'CN.', 'KS.',  # Titles
        'TP.', 'Q.', 'P.',  # Locations
        'tr.', 'trang', 'tr',  # Pages
        'VD.', 'VD', 'CHÚ Ý',  # Examples
        'Số', 'số',  # Numbers
    ]
    
    # Replace abbreviations temporarily
    temp_text = text
    abbrev_map = {}
    for i, abbr in enumerate(abbreviations):
        placeholder = f"__ABBR{i}__"
        temp_text = temp_text.replace(abbr, placeholder)
        abbrev_map[placeholder] = abbr
    
    # Split on sentence terminators
    # Vietnamese uses . ! ? as primary terminators
    sentences = re.split(r'([.!?]+[\s\n]+)', temp_text)
    
    # Reconstruct sentences with their terminators
    result = []
    for i in range(0, len(sentences) - 1, 2):
        sentence = sentences[i]
        terminator = sentences[i + 1] if i + 1 < len(sentences) else ''
        combined = (sentence + terminator).strip()
        
        # Restore abbreviations
        for placeholder, abbr in abbrev_map.items():
            combined = combined.replace(placeholder, abbr)
        
        if combined:
            result.append(combined)
    
    # Handle last sentence if no terminator
    if len(sentences) % 2 == 1 and sentences[-1].strip():
        last = sentences[-1].strip()
        for placeholder, abbr in abbrev_map.items():
            last = last.replace(placeholder, abbr)
        result.append(last)
    
    # Filter out very short sentences (likely fragments)
    result = [s for s in result if len(s.strip()) > 3]
    
    return result


def normalize_whitespace(text: str) -> str:
    """
    Normalize whitespace while preserving paragraph breaks.
    
    Args:
        text: Input text
        
    Returns:
        Text with normalized whitespace
    """
    # Preserve paragraph breaks (2+ newlines)
    paragraphs = re.split(r'\n\s*\n', text)
    
    # Clean each paragraph
    cleaned = []
    for para in paragraphs:
        # Collapse multiple spaces
        para = re.sub(r' +', ' ', para)
        # Collapse multiple newlines within paragraph
        para = re.sub(r'\n+', ' ', para)
        para = para.strip()
        if para:
            cleaned.append(para)
    
    return '\n\n'.join(cleaned)


def remove_headers_footers(text: str, page_number: int) -> str:
    """
    Remove common header/footer patterns from page text.
    
    Args:
        text: Page text
        page_number: Current page number
        
    Returns:
        Text with headers/footers removed
    """
    lines = text.split('\n')
    
    # Remove lines that are likely headers/footers
    filtered = []
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        
        # Skip empty lines
        if not line_stripped:
            continue
        
        # Skip lines with only page numbers
        if re.match(r'^[\d\s\-]+$', line_stripped):
            continue
        
        # Skip very short lines at top/bottom (likely headers/footers)
        if (i < 3 or i > len(lines) - 3) and len(line_stripped) < 50:
            # Check if it's a common header/footer pattern
            if any(pattern in line_stripped.lower() for pattern in [
                'trang', 'page', 'chương', 'chapter', 'phần', 'mục lục'
            ]):
                continue
        
        filtered.append(line)
    
    return '\n'.join(filtered)


def is_valid_chunk(chunk: str, min_length: int = 50) -> bool:
    """
    Validate if chunk contains meaningful content.
    
    Args:
        chunk: Text chunk
        min_length: Minimum character length
        
    Returns:
        True if chunk is valid
    """
    if not chunk or len(chunk.strip()) < min_length:
        return False
    
    # Check if chunk is mostly alphanumeric
    alphanum_ratio = sum(c.isalnum() for c in chunk) / len(chunk)
    if alphanum_ratio < 0.5:
        return False
    
    # Check if chunk has reasonable word count
    words = chunk.split()
    if len(words) < 10:
        return False
    
    return True


def estimate_tokens(text: str) -> int:
    """
    Estimate token count for Vietnamese text.
    Vietnamese words are typically 1-2 tokens.
    
    Args:
        text: Input text
        
    Returns:
        Estimated token count
    """
    # Split on whitespace and count
    words = text.split()
    # Vietnamese: ~1.3 tokens per word on average
    return int(len(words) * 1.3)
