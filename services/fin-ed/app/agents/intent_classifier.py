"""
Intent Classifier for routing user messages to appropriate agents.

Uses rule-based pattern matching for common Vietnamese phrases (fast),
with LLM fallback for ambiguous cases.
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


class IntentType(str, Enum):
    """Intent types for message routing."""
    BUDGET_QUERY = "budget_query"
    EDUCATION_QUERY = "education_query"
    REPORT_REQUEST = "report_request"
    GREETING = "greeting"
    OUT_OF_DOMAIN = "out_of_domain"


@dataclass
class IntentResult:
    """Result of intent classification."""
    intent: str
    confidence: float
    requires_budget: bool
    requires_advice: bool
    requires_report: bool
    detected_entities: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "intent": self.intent,
            "confidence": self.confidence,
            "requires_budget": self.requires_budget,
            "requires_advice": self.requires_advice,
            "requires_report": self.requires_report,
            "detected_entities": self.detected_entities
        }


class IntentPatterns:
    """Vietnamese and English patterns for intent detection."""
    
    BUDGET_PATTERNS = [
        r"chi ti[eê]u",
        r"[đd][aã] ti[eê]u",
        r"ti[eê]u bao nhi[eê]u",
        r"c[oò]n bao nhi[eê]u",
        r"ng[aâ]n s[aá]ch",
        r"giao d[iị]ch",
        r"s[oố] d[uư]",
        r"t[aà]i kho[aả]n",
        r"[đd][aã] chi",
        r"t[oổ]ng chi",
        r"thu nh[aậ]p",
        r"ti[eề]n l[uư][oơ]ng",
        r"l[uư][oơ]ng th[aá]ng",
        r"spending",
        r"transaction",
        r"budget",
        r"balance",
        r"expense",
    ]
    
    EDUCATION_PATTERNS = [
        r"[đd][aầ]u t[uư]",
        r"ti[eế]t ki[eệ]m",
        r"thu[eế]",
        r"b[aả]o hi[eể]m",
        r"l[aã]i su[aấ]t",
        r"t[uư] v[aấ]n",
        r"c[aá]ch ([đd][aầ]u t[uư]|ti[eế]t ki[eệ]m|qu[aả]n l[yý])",
        r"(l[aà]m sao|th[eế] n[aà]o|nh[uư] th[eế] n[aà]o)",
        r"gi[aả]i th[ií]ch",
        r"h[oọ]c c[aá]ch",
        r"h[uư][oớ]ng d[aẫ]n",
        r"ki[eế]n th[uứ]c",
        r"l[aạ]m ph[aá]t",
        r"ch[uứ]ng kho[aá]n",
        r"c[oổ] phi[eế]u",
        r"tr[aá]i phi[eế]u",
        r"qu[yỹ] m[oở]",
        r"etf",
        r"crypto",
        r"bitcoin",
        r"v[aà]ng",
        r"b[aấ]t [đd][oộ]ng s[aả]n",
        r"invest",
        r"saving",
        r"financial advice",
        r"how to",
    ]
    
    REPORT_PATTERNS = [
        r"t[oổ]ng k[eế]t",
        r"b[aá]o c[aá]o",
        r"th[oố]ng k[eê]",
        r"summary",
        r"report",
        r"ph[aâ]n t[ií]ch",
        r"t[oổ]ng h[oợ]p",
        r"xu[aấ]t b[aá]o c[aá]o",
        r"bi[eể]u [đd][oồ]",
        r"chart",
    ]
    
    GREETING_PATTERNS = [
        r"^xin ch[aà]o",
        r"^ch[aà]o b[aạ]n",
        r"^ch[aà]o",
        r"^hello",
        r"^hi\b",
        r"^hey\b",
        r"^good (morning|afternoon|evening)",
        r"^c[aả]m [oơ]n",
        r"^thank",
        r"^bye",
        r"^t[aạ]m bi[eệ]t",
    ]
    
    TIME_PATTERNS = {
        "today": [r"h[oô]m nay", r"today", r"ng[aà]y h[oô]m nay"],
        "this_week": [r"tu[aầ]n n[aà]y", r"tu[aầ]n nay", r"this week"],
        "this_month": [r"th[aá]ng n[aà]y", r"th[aá]ng nay", r"this month"],
        "last_month": [r"th[aá]ng tr[uư][oớ]c", r"th[aá]ng v[uừ]a r[oồ]i", r"last month"],
        "this_year": [r"n[aă]m nay", r"n[aă]m n[aà]y", r"this year"],
        "last_year": [r"n[aă]m tr[uư][oớ]c", r"n[aă]m ngo[aá]i", r"last year"],
    }
    
    CATEGORY_PATTERNS = {
        "food": [r"[aă]n u[oố]ng", r"[đd][oồ] [aă]n", r"food", r"restaurant", r"nh[aà] h[aà]ng", r"c[aà] ph[eê]"],
        "transport": [r"[đd]i l[aạ]i", r"x[aă]ng", r"xe", r"transport", r"grab", r"taxi"],
        "entertainment": [r"gi[aả]i tr[ií]", r"vui ch[oơ]i", r"entertainment", r"movie", r"phim"],
        "shopping": [r"shopping", r"mua s[aắ]m", r"qu[aầ]n [aá]o", r"clothes"],
        "bills": [r"h[oó]a [đd][oơ]n", r"bills", r"[đd]i[eệ]n", r"n[uư][oớ]c", r"internet"],
        "health": [r"s[uứ]c kh[oỏ]e", r"health", r"thu[oố]c", r"b[eệ]nh vi[eệ]n", r"kh[aá]m"],
        "education": [r"h[oọ]c ph[ií]", r"s[aá]ch", r"kh[oó]a h[oọ]c", r"education", r"course"],
    }


class IntentClassifier:
    """
    Intent classifier using rule-based patterns with LLM fallback.
    
    Flow:
    1. Check greeting patterns first (fast, common)
    2. Check domain-specific patterns (budget, education, report)
    3. Extract entities (time, category, amount)
    4. Use LLM fallback for ambiguous cases
    """
    
    def __init__(self, llm_client=None, confidence_threshold: float = 0.7):
        """
        Initialize intent classifier.
        
        Args:
            llm_client: Optional LLMClient for fallback classification
            confidence_threshold: Minimum confidence for rule-based classification
        """
        self.llm_client = llm_client
        self.confidence_threshold = confidence_threshold
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile regex patterns for efficient matching."""
        self._budget_re = [re.compile(p, re.IGNORECASE) for p in IntentPatterns.BUDGET_PATTERNS]
        self._education_re = [re.compile(p, re.IGNORECASE) for p in IntentPatterns.EDUCATION_PATTERNS]
        self._report_re = [re.compile(p, re.IGNORECASE) for p in IntentPatterns.REPORT_PATTERNS]
        self._greeting_re = [re.compile(p, re.IGNORECASE) for p in IntentPatterns.GREETING_PATTERNS]
        
        self._time_re = {
            k: [re.compile(p, re.IGNORECASE) for p in v]
            for k, v in IntentPatterns.TIME_PATTERNS.items()
        }
        self._category_re = {
            k: [re.compile(p, re.IGNORECASE) for p in v]
            for k, v in IntentPatterns.CATEGORY_PATTERNS.items()
        }
    
    async def classify(self, message: str, use_llm_fallback: bool = True) -> IntentResult:
        """
        Classify user message intent.
        
        Args:
            message: User message to classify
            use_llm_fallback: Whether to use LLM for ambiguous cases
            
        Returns:
            IntentResult with intent type, confidence, and entities
        """
        message = message.strip()
        if not message:
            return IntentResult(
                intent=IntentType.OUT_OF_DOMAIN.value,
                confidence=1.0,
                requires_budget=False,
                requires_advice=False,
                requires_report=False
            )
        
        # Extract entities first
        entities = self._extract_entities(message)
        
        # Rule-based classification
        intent, confidence = self._rule_based_classify(message)
        
        # Use LLM fallback if confidence is low
        if confidence < self.confidence_threshold and use_llm_fallback and self.llm_client:
            logger.info(f"Low confidence ({confidence:.2f}), using LLM fallback")
            intent, confidence = await self._llm_classify(message)
        
        # Determine requirements based on intent
        requires_budget = intent == IntentType.BUDGET_QUERY.value
        requires_advice = intent == IntentType.EDUCATION_QUERY.value
        requires_report = intent == IntentType.REPORT_REQUEST.value
        
        result = IntentResult(
            intent=intent,
            confidence=confidence,
            requires_budget=requires_budget,
            requires_advice=requires_advice,
            requires_report=requires_report,
            detected_entities=entities
        )
        
        logger.info(f"Classified intent: {intent} (confidence: {confidence:.2f})")
        return result
    
    def _rule_based_classify(self, message: str) -> Tuple[str, float]:
        """
        Rule-based intent classification.
        
        Returns:
            Tuple of (intent, confidence)
        """
        message_lower = message.lower()
        
        # Check greeting first (high priority for short messages)
        greeting_score = self._count_matches(message_lower, self._greeting_re)
        if greeting_score > 0 and len(message) < 50:
            return IntentType.GREETING.value, min(0.95, 0.7 + greeting_score * 0.1)
        
        # Count matches for each intent
        budget_score = self._count_matches(message_lower, self._budget_re)
        education_score = self._count_matches(message_lower, self._education_re)
        report_score = self._count_matches(message_lower, self._report_re)
        
        # Report patterns have higher priority (explicit request)
        if report_score > 0:
            report_score += 1.5
        
        # Calculate scores
        scores = {
            IntentType.BUDGET_QUERY.value: budget_score,
            IntentType.EDUCATION_QUERY.value: education_score,
            IntentType.REPORT_REQUEST.value: report_score,
        }
        
        # Find best match
        best_intent = max(scores, key=scores.get)
        best_score = scores[best_intent]
        
        if best_score == 0:
            # No patterns matched - check if it's financial-related
            if self._is_financial_related(message_lower):
                return IntentType.EDUCATION_QUERY.value, 0.5
            return IntentType.OUT_OF_DOMAIN.value, 0.6
        
        # Calculate confidence based on score and exclusivity
        total_score = sum(scores.values())
        if total_score > 0:
            exclusivity = best_score / total_score
            confidence = min(0.95, 0.5 + best_score * 0.15 + exclusivity * 0.2)
        else:
            confidence = 0.5
        
        return best_intent, confidence
    
    def _count_matches(self, text: str, patterns: List[re.Pattern]) -> int:
        """Count number of pattern matches in text."""
        return sum(1 for p in patterns if p.search(text))
    
    def _is_financial_related(self, message: str) -> bool:
        """Check if message is related to finance."""
        financial_keywords = [
            "tiền", "money", "vnd", "đồng", "usd", "dollar",
            "tài chính", "finance", "financial", "bank", "ngân hàng"
        ]
        return any(kw in message.lower() for kw in financial_keywords)
    
    def _extract_entities(self, message: str) -> Dict[str, Any]:
        """
        Extract entities from message.
        
        Returns:
            Dict with time_range, category, amount, etc.
        """
        entities = {}
        message_lower = message.lower()
        
        # Extract time range
        for time_key, patterns in self._time_re.items():
            if any(p.search(message_lower) for p in patterns):
                entities["time_range"] = time_key
                break
        
        # Extract categories
        detected_categories = []
        for cat_key, patterns in self._category_re.items():
            if any(p.search(message_lower) for p in patterns):
                detected_categories.append(cat_key)
        if detected_categories:
            entities["categories"] = detected_categories
        
        # Extract amount patterns
        amount_pattern = r"(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?)\s*(triệu|nghìn|k|tr|m|vnd|đồng)?"
        amount_matches = re.findall(amount_pattern, message_lower, re.IGNORECASE)
        if amount_matches:
            entities["amounts"] = [
                {"value": m[0].replace(",", "").replace(".", ""), "unit": m[1] or "vnd"}
                for m in amount_matches
            ]
        
        return entities
    
    async def _llm_classify(self, message: str) -> Tuple[str, float]:
        """
        Use LLM for intent classification fallback.
        
        Returns:
            Tuple of (intent, confidence)
        """
        if not self.llm_client:
            return IntentType.OUT_OF_DOMAIN.value, 0.5
        
        try:
            system_prompt = """Bạn là hệ thống phân loại intent cho ứng dụng tài chính.
Phân loại tin nhắn người dùng vào một trong các intent sau:
- budget_query: Hỏi về chi tiêu, giao dịch, ngân sách, số dư
- education_query: Hỏi về kiến thức tài chính, đầu tư, tiết kiệm, tư vấn
- report_request: Yêu cầu báo cáo, thống kê, tổng kết
- greeting: Chào hỏi, cảm ơn
- out_of_domain: Không liên quan đến tài chính

Trả lời CHÍNH XÁC theo format:
INTENT: <intent_type>
CONFIDENCE: <0.0-1.0>"""

            user_prompt = f"Tin nhắn: {message}"
            
            response = await self.llm_client.generate(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=50,
                temperature=0.1
            )
            
            # Parse response
            text = response.answer if hasattr(response, 'answer') else str(response)
            
            intent = IntentType.OUT_OF_DOMAIN.value
            confidence = 0.7
            
            if "INTENT:" in text:
                intent_match = re.search(r"INTENT:\s*(\w+)", text)
                if intent_match:
                    intent_str = intent_match.group(1).lower()
                    if intent_str in [e.value for e in IntentType]:
                        intent = intent_str
            
            if "CONFIDENCE:" in text:
                conf_match = re.search(r"CONFIDENCE:\s*([\d.]+)", text)
                if conf_match:
                    confidence = min(1.0, max(0.0, float(conf_match.group(1))))
            
            return intent, confidence
            
        except Exception as e:
            logger.error(f"LLM classification failed: {e}")
            return IntentType.OUT_OF_DOMAIN.value, 0.5
    
    def classify_sync(self, message: str) -> IntentResult:
        """
        Synchronous classification (rule-based only, no LLM).
        
        Useful for quick classification without async context.
        """
        message = message.strip()
        if not message:
            return IntentResult(
                intent=IntentType.OUT_OF_DOMAIN.value,
                confidence=1.0,
                requires_budget=False,
                requires_advice=False,
                requires_report=False
            )
        
        entities = self._extract_entities(message)
        intent, confidence = self._rule_based_classify(message)
        
        return IntentResult(
            intent=intent,
            confidence=confidence,
            requires_budget=intent == IntentType.BUDGET_QUERY.value,
            requires_advice=intent == IntentType.EDUCATION_QUERY.value,
            requires_report=intent == IntentType.REPORT_REQUEST.value,
            detected_entities=entities
        )


# Singleton instance
intent_classifier = IntentClassifier()


def get_intent_classifier(llm_client=None) -> IntentClassifier:
    """
    Get or create intent classifier instance.
    
    Args:
        llm_client: Optional LLMClient for fallback
        
    Returns:
        IntentClassifier instance
    """
    global intent_classifier
    if llm_client is not None:
        intent_classifier = IntentClassifier(llm_client=llm_client)
    return intent_classifier
