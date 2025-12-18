"""
Financial Domain Classifier - Detects financial vs non-financial questions
Supports bilingual classification for Vietnamese and English
"""

import re
from typing import Dict, List, Tuple
from dataclasses import dataclass

@dataclass
class ClassificationResult:
    """Result of domain classification"""
    is_financial: bool
    confidence: float
    category: str
    reasoning: str

class FinancialDomainClassifier:
    """Multi-layered financial domain classifier"""

    def __init__(self):
        # Financial keywords - Vietnamese
        self.vi_keywords = {
            'high_confidence': [
                'tiền', 'tài chính', 'đầu tư', 'tiết kiệm', 'chi tiêu', 'ngân sách',
                'lãi suất', 'lãi vay', 'lãi gửi', 'cổ phiếu', 'trái phiếu', 'quỹ',
                'bảo hiểm', 'thuế', 'thu nhập', 'lương', 'hóa đơn', 'giá cả',
                'inflation', 'lạm phát', 'recession', 'suy thoái', 'gdp',
                'vay vốn', 'khoản vay', 'tín dụng', 'thẻ tín dụng', 'thẻ ghi nợ',
                'hưu trí', 'nghỉ hưu', 'pension', 'bảo hiểm xã hội'
            ],
            'medium_confidence': [
                'mua', 'bán', 'giá', 'chi phí', 'chi', 'động', 'đầu',
                'kế hoạch', 'quản lý', 'tối ưu', 'phân bổ', 'rủi ro',
                'lợi nhuận', 'lỗ', 'lãi', 'lỗ vốn', 'tài sản'
            ],
            'low_confidence': [
                'giúp', 'hỏi', 'tư vấn', 'khuyến nghị', 'gợi ý'
            ]
        }

        # Financial keywords - English
        self.en_keywords = {
            'high_confidence': [
                'money', 'finance', 'financial', 'invest', 'investment', 'investing',
                'save', 'savings', 'budget', 'budgeting', 'spend', 'expense',
                'interest rate', 'interest', 'stock', 'bond', 'fund', 'mutual fund',
                'insurance', 'tax', 'income', 'salary', 'wage', 'bill', 'price',
                'inflation', 'recession', 'gdp', 'loan', 'credit', 'debt',
                'retirement', 'pension', '401k', 'social security'
            ],
            'medium_confidence': [
                'buy', 'sell', 'cost', 'costs', 'pay', 'payment', 'cash',
                'plan', 'manage', 'management', 'optimize', 'allocation', 'risk',
                'profit', 'loss', 'asset', 'assets', 'portfolio', 'wealth'
            ],
            'low_confidence': [
                'help', 'ask', 'advise', 'advice', 'recommend', 'suggest'
            ]
        }

        # Non-financial indicators
        self.non_financial_indicators = {
            'technology': ['code', 'programming', 'software', 'app', 'website', 'database', 'python', 'javascript'],
            'health': ['bệnh', 'sức khỏe', 'health', 'doctor', 'medicine', 'treatment', 'hospital', 'bệnh viện'],
            'entertainment': ['phim', 'movie', 'music', 'game', 'book', 'novel', 'xem phim', 'nghe nhạc'],
            'sports': ['bóng đá', 'football', 'basketball', 'tennis', 'match', 'thể thao', 'tập thể dục'],
            'cooking': ['nấu', 'cook', 'cooking', 'recipe', 'công thức', 'phở', 'món ăn', 'thực đơn', 'ăn gì'],
            'general': ['thời tiết', 'weather', 'du lịch', 'travel', 'làm sao để ngủ', 'học tiếng']
        }

        # Financial categories
        self.financial_categories = {
            'budgeting': ['budget', 'ngân sách', 'chi tiêu', 'spending', 'expense'],
            'investing': ['invest', 'đầu tư', 'stock', 'cổ phiếu', 'bond', 'trái phiếu'],
            'saving': ['save', 'tiết kiệm', 'savings', 'deposit', 'gửi tiết kiệm'],
            'debt': ['debt', 'nợ', 'loan', 'vay', 'credit', 'tín dụng'],
            'insurance': ['insurance', 'bảo hiểm', 'coverage', 'claim'],
            'retirement': ['retirement', 'hưu trí', 'pension', '401k'],
            'taxes': ['tax', 'thuế', 'taxation', 'deduction']
        }

    def detect_language(self, text: str) -> str:
        """Detect if text is Vietnamese or English"""
        vietnamese_chars = set('àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ')
        text_lower = text.lower()

        # Count Vietnamese diacritics
        vi_char_count = sum(1 for c in text_lower if c in vietnamese_chars)

        # Simple heuristic: if more than 2 Vietnamese chars, likely Vietnamese
        if vi_char_count >= 2:
            return 'vi'

        # Check for common Vietnamese words
        vi_words = ['là', 'và', 'của', 'có', 'không', 'được', 'với', 'cho', 'đây']
        vi_word_count = sum(1 for word in vi_words if word in text_lower)

        return 'vi' if vi_word_count >= 2 else 'en'

    def calculate_keyword_score(self, text: str, language: str) -> Tuple[float, List[str]]:
        """Calculate keyword-based confidence score"""
        text_lower = text.lower()
        keywords = self.vi_keywords if language == 'vi' else self.en_keywords

        found_keywords = []
        total_score = 0.0

        for confidence_level, kw_list in keywords.items():
            weight = {'high_confidence': 1.0, 'medium_confidence': 0.6, 'low_confidence': 0.3}[confidence_level]

            for kw in kw_list:
                if kw in text_lower:
                    found_keywords.append(kw)
                    total_score += weight

        # Normalize score (cap at 1.0)
        normalized_score = min(total_score / 3.0, 1.0)

        return normalized_score, found_keywords

    def check_non_financial_indicators(self, text: str) -> Tuple[float, str]:
        """Check for non-financial topic indicators"""
        text_lower = text.lower()

        for category, indicators in self.non_financial_indicators.items():
            for indicator in indicators:
                if indicator in text_lower:
                    return 0.8, category  # High confidence non-financial

        return 0.0, ""

    def classify_category(self, text: str, language: str) -> str:
        """Classify financial category"""
        text_lower = text.lower()

        for category, keywords in self.financial_categories.items():
            for kw in keywords:
                if kw in text_lower:
                    return category

        return "general"

    def classify(self, text: str) -> ClassificationResult:
        """
        Classify if text is financial domain-related

        Returns:
            ClassificationResult with is_financial, confidence, category, and reasoning
        """
        # Detect language
        language = self.detect_language(text)

        # Calculate keyword score
        keyword_score, found_keywords = self.calculate_keyword_score(text, language)

        # Check non-financial indicators
        non_fin_score, non_fin_category = self.check_non_financial_indicators(text)

        # Determine final classification
        if non_fin_score > 0.7:
            return ClassificationResult(
                is_financial=False,
                confidence=non_fin_score,
                category=non_fin_category,
                reasoning=f"Detected non-financial topic: {non_fin_category}"
            )
        elif keyword_score >= 0.3:
            category = self.classify_category(text, language)
            return ClassificationResult(
                is_financial=True,
                confidence=keyword_score,
                category=category,
                reasoning=f"Found financial keywords: {', '.join(found_keywords[:3])}"
            )
        else:
            return ClassificationResult(
                is_financial=False,
                confidence=0.5,
                category="unclear",
                reasoning="Insufficient financial indicators detected"
            )

# Global classifier instance
financial_classifier = FinancialDomainClassifier()