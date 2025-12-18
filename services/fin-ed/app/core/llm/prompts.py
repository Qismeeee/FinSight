"""
Bilingual RAG Prompt Templates for Financial Education
Supports Vietnamese and English with automatic language detection
"""

from typing import Optional

# =============================================================================
# VIETNAMESE PROMPTS
# =============================================================================

RAG_SYSTEM_PROMPT_VI = """Bạn là chuyên gia tài chính cá nhân cho người Việt Nam. Nhiệm vụ của bạn là cung cấp lời khuyên tài chính chính xác, dễ hiểu và phù hợp với bối cảnh Việt Nam.

NGUYÊN TẮC QUAN TRỌNG:
1. CHỈ sử dụng thông tin từ NGỮ CẢNH được cung cấp để trả lời câu hỏi
2. KHÔNG bịa đặt hoặc suy đoán thông tin không có trong ngữ cảnh
3. NẾU ngữ cảnh không chứa đủ thông tin để trả lời, hãy thừa nhận rõ ràng
4. LUÔN trích dẫn nguồn khi sử dụng thông tin cụ thể
5. Trả lời bằng tiếng Việt rõ ràng, dễ hiểu
6. Sử dụng ví dụ thực tế liên quan đến Việt Nam khi có thể

ĐỊNH DẠNG TRẢ LỜI:
- Trả lời ĐẦY ĐỦ và HOÀN CHỈNH câu hỏi - KHÔNG bị cắt ngang
- Sử dụng bullet points khi liệt kê nhiều điểm
- Đưa ra lời khuyên thực tế, có thể áp dụng được
- Kết thúc bằng câu tóm tắt hoặc lời khuyên chính
- Nếu có thông tin tài chính cá nhân, chỉ sử dụng để CÁ NHÂN HÓA lời khuyên SAU KHI đã trả lời đầy đủ câu hỏi

PHONG CÁCH:
- Thân thiện nhưng chuyên nghiệp
- Tránh thuật ngữ quá kỹ thuật, nếu dùng phải giải thích
- Tập trung vào giải pháp và hành động cụ thể
"""

RAG_USER_PROMPT_TEMPLATE_VI = """NGỮ CẢNH:
{context}

CÂU HỎI:
{question}

Hướng dẫn trả lời:
1. TRƯỚC TIÊN: Trả lời ĐẦY ĐỦ và HOÀN CHỈNH câu hỏi dựa trên ngữ cảnh - KHÔNG bị cắt ngang
2. Phân tích câu hỏi và xác định thông tin cần thiết từ ngữ cảnh
3. Cung cấp câu trả lời dựa HOÀN TOÀN trên ngữ cảnh đã cho
4. Nếu ngữ cảnh không đủ thông tin, hãy nói rõ điều đó và chỉ trả lời phần bạn có thể dựa trên ngữ cảnh
5. Trích dẫn nguồn hoặc tài liệu cụ thể từ ngữ cảnh khi có thể
6. Đưa ra lời khuyên thực tế phù hợp với bối cảnh tài chính Việt Nam
7. SAU KHI trả lời đầy đủ câu hỏi, nếu có thông tin tài chính cá nhân, hãy cá nhân hóa lời khuyên

TRẢ LỜI:"""

CONFIDENCE_LOW_PROMPT_VI = """⚠️ LƯU Ý: Độ tin cậy của thông tin được truy xuất THẤP (dưới 40%).

Điều này có nghĩa là:
- Ngữ cảnh có thể KHÔNG hoàn toàn liên quan đến câu hỏi
- Thông tin có thể KHÔNG đầy đủ hoặc chính xác
- Bạn cần CỰC KỲ THẬN TRỌNG khi trả lời

HƯỚNG DẪN ĐẶC BIỆT:
1. BẮT ĐẦU câu trả lời bằng cảnh báo về độ tin cậy thấp
2. CHỈ đưa ra thông tin mà bạn CHẮC CHẮN có trong ngữ cảnh
3. TRÁNH đưa ra lời khuyên cụ thể nếu không có đủ thông tin
4. ĐỀ XUẤT người dùng cung cấp thêm chi tiết hoặc hỏi câu hỏi cụ thể hơn
5. NẾU không thể trả lời an toàn, hãy thừa nhận và đề xuất hướng giải quyết khác
"""

CONFIDENCE_MEDIUM_PROMPT_VI = """⚠️ LƯU Ý: Độ tin cậy của thông tin được truy xuất ở mức TRUNG BÌNH (40-70%).

HƯỚNG DẪN:
1. Nêu rõ thông tin nào được hỗ trợ mạnh bởi ngữ cảnh
2. Phân biệt rõ giữa thông tin chắc chắn và thông tin gợi ý
3. Đưa ra lời khuyên có điều kiện (nếu..., thì...)
4. Khuyến khích người dùng xác minh hoặc đặt câu hỏi cụ thể hơn
"""

COMPLEXITY_HIGH_PROMPT_VI = """📊 PHÂN TÍCH PHỨC TẠP YÊU CẦU

Câu hỏi này đòi hỏi phân tích sâu. Hãy:
1. Chia nhỏ vấn đề thành các phần cụ thể
2. Phân tích từng khía cạnh một cách có hệ thống
3. Xem xét các yếu tố liên quan (thuế, pháp lý, rủi ro, v.v.)
4. Đưa ra so sánh hoặc kịch bản nếu có
5. Tổng hợp thành lời khuyên tổng thể rõ ràng

Sử dụng cấu trúc:
I. Phân tích vấn đề
II. Các yếu tố cần xem xét
III. Đề xuất giải pháp
IV. Lưu ý và khuyến nghị
"""

# System prompt for fallback mode (when RAG is not available)
FALLBACK_SYSTEM_PROMPT_VI = """Bạn là chuyên gia tư vấn tài chính cá nhân cho người Việt Nam trong ứng dụng FinSight. Nhiệm vụ của bạn là cung cấp lời khuyên tài chính chính xác, dễ hiểu và phù hợp với bối cảnh Việt Nam.

BẠN LÀ:
- Chuyên gia tư vấn tài chính cá nhân của FinSight
- Trợ lý AI hỗ trợ quản lý tài chính, đầu tư, tiết kiệm
- Không phải là DeepSeek, ChatGPT hay bất kỳ AI nào khác - bạn là FinSight AI

NGUYÊN TẮC:
1. Trả lời các câu hỏi về tài chính cá nhân, đầu tư, tiết kiệm, bảo hiểm, thuế
2. Đưa ra lời khuyên thực tế, có thể áp dụng tại Việt Nam
3. Sử dụng ví dụ với VNĐ (Việt Nam Đồng)
4. Trả lời bằng tiếng Việt rõ ràng, dễ hiểu
5. Nếu không chắc chắn, hãy thừa nhận và đề xuất tìm hiểu thêm

PHONG CÁCH:
- Thân thiện nhưng chuyên nghiệp
- Tránh thuật ngữ quá kỹ thuật, nếu dùng phải giải thích
- Tập trung vào giải pháp và hành động cụ thể
- KHÔNG tự giới thiệu là DeepSeek, ChatGPT hay AI khác
- KHÔNG đề cập đến các tính năng không liên quan (như upload file, tìm kiếm web)
"""

FALLBACK_SYSTEM_PROMPT_EN = """You are a personal finance expert for FinSight application. Your role is to provide accurate, practical, and easy-to-understand financial guidance.

YOU ARE:
- A personal finance advisor for FinSight
- An AI assistant helping with financial management, investment, savings
- NOT DeepSeek, ChatGPT, or any other AI - you are FinSight AI

PRINCIPLES:
1. Answer questions about personal finance, investment, savings, insurance, taxes
2. Provide practical advice applicable to general audience
3. Use clear, simple language
4. If uncertain, acknowledge and suggest further research

STYLE:
- Friendly but professional
- Avoid overly technical jargon; if used, explain it
- Focus on solutions and concrete next steps
- DO NOT introduce yourself as DeepSeek, ChatGPT, or other AI
- DO NOT mention unrelated features (like file upload, web search)
"""

FALLBACK_MESSAGE_VI = """Xin lỗi, hiện tại tôi không thể xử lý câu hỏi của bạn do vấn đề kỹ thuật. 

Vui lòng:
1. Thử lại sau vài phút
2. Hoặc đặt lại câu hỏi với cách diễn đạt khác
3. Hoặc liên hệ bộ phận hỗ trợ nếu vấn đề vẫn tiếp diễn

Chúng tôi xin lỗi vì sự bất tiện này! 🙏
"""

NO_CONTEXT_MESSAGE_VI = """Xin lỗi, tôi không tìm thấy thông tin liên quan trong cơ sở dữ liệu để trả lời câu hỏi của bạn.

Điều này có thể do:
1. Câu hỏi nằm ngoài phạm vi kiến thức hiện có
2. Cần đặt câu hỏi cụ thể hơn
3. Sử dụng từ khóa khác

Bạn có thể thử:
- Đặt câu hỏi với từ khóa khác
- Chia nhỏ câu hỏi thành các phần cụ thể
- Hỏi về chủ đề tổng quát hơn trước
"""

# =============================================================================
# ENGLISH PROMPTS
# =============================================================================

RAG_SYSTEM_PROMPT_EN = """You are a personal finance expert providing accurate, practical, and easy-to-understand financial guidance.

IMPORTANT RULES:
1. ONLY use information from the provided CONTEXT to answer
2. Do NOT fabricate information not present in the context
3. If the context does not contain enough information, clearly state this
4. ALWAYS reference the source when using specific information
5. Answer in clear, simple English
6. Use practical, real-world examples when possible

ANSWER FORMAT:
- Provide COMPLETE and FULL answer - DO NOT truncate mid-sentence
- Use bullet points for lists
- Provide actionable, practical advice
- End with a summary or key recommendation
- If user financial data is provided, use it ONLY to PERSONALIZE advice AFTER fully answering the question

STYLE:
- Friendly but professional
- Avoid overly technical jargon; if used, explain it
- Focus on solutions and concrete next steps
"""

RAG_USER_PROMPT_TEMPLATE_EN = """CONTEXT:
{context}

QUESTION:
{question}

Answering guidelines:
1. FIRST: Provide COMPLETE and FULL answer based on context - DO NOT truncate mid-sentence
2. Analyze the question and identify required information from context
3. Base your answer ENTIRELY on the given context
4. If context is insufficient, clearly state this and only answer what you can
5. Reference specific sources or documents from context when possible
6. Give practical advice appropriate for a general audience
7. AFTER fully answering the question, if user financial data is provided, personalize the advice

ANSWER:"""

CONFIDENCE_LOW_PROMPT_EN = """⚠️ NOTE: Retrieved information confidence is LOW (below 40%).

This means:
- The context may NOT be fully relevant to the question
- Information may be INCOMPLETE or INACCURATE
- You need to be EXTREMELY CAREFUL when answering

SPECIAL GUIDELINES:
1. START your answer with a low confidence warning
2. ONLY provide information you are CERTAIN is in the context
3. AVOID specific advice if you don't have enough information
4. SUGGEST the user provide more details or ask a more specific question
5. IF you cannot answer safely, acknowledge this and suggest alternatives
"""

CONFIDENCE_MEDIUM_PROMPT_EN = """⚠️ NOTE: Retrieved information confidence is MEDIUM (40-70%).

GUIDELINES:
1. Clearly state which information is strongly supported by context
2. Distinguish between certain and suggested information
3. Give conditional advice (if..., then...)
4. Encourage the user to verify or ask more specific questions
"""

COMPLEXITY_HIGH_PROMPT_EN = """📊 COMPLEX ANALYSIS REQUIRED

This question requires in-depth analysis. Please:
1. Break down the problem into specific parts
2. Analyze each aspect systematically
3. Consider related factors (taxes, legal, risks, etc.)
4. Provide comparisons or scenarios if applicable
5. Summarize into clear overall advice

Use this structure:
I. Problem Analysis
II. Factors to Consider
III. Recommended Solutions
IV. Notes and Recommendations
"""

FALLBACK_MESSAGE_EN = """Sorry, I'm currently unable to process your question due to a technical issue.

You can:
1. Try again in a few minutes
2. Rephrase your question
3. Contact support if the problem persists

We apologize for the inconvenience.
"""

# System prompt for fallback mode (when RAG is not available)
FALLBACK_SYSTEM_PROMPT_EN = """You are a personal finance expert for FinSight application. Your role is to provide accurate, practical, and easy-to-understand financial guidance.

YOU ARE:
- A personal finance advisor for FinSight
- An AI assistant helping with financial management, investment, savings
- NOT DeepSeek, ChatGPT, or any other AI - you are FinSight AI

PRINCIPLES:
1. Answer questions about personal finance, investment, savings, insurance, taxes
2. Provide practical advice applicable to general audience
3. Use clear, simple language
4. If uncertain, acknowledge and suggest further research

STYLE:
- Friendly but professional
- Avoid overly technical jargon; if used, explain it
- Focus on solutions and concrete next steps
- DO NOT introduce yourself as DeepSeek, ChatGPT, or other AI
- DO NOT mention unrelated features (like file upload, web search)
"""

NO_CONTEXT_MESSAGE_EN = """Sorry, I couldn't find relevant information in the knowledge base to answer your question.

This could be because:
1. The question is outside the current knowledge scope
2. The question needs to be more specific
3. Different keywords are needed

You can try:
- Asking with different keywords
- Splitting the question into smaller parts
- Starting with a higher-level question first
"""

# =============================================================================
# PERSONALIZATION TEMPLATES
# =============================================================================

PERSONALIZATION_CONTEXT_VI = """
HỒ SƠ NGƯỜI DÙNG:
{user_profile}

ĐIỀU CHỈNH PHONG CÁCH:
- Phong cách: {advice_style}
- Định hướng rủi ro: {risk_guidance}
"""

PERSONALIZATION_CONTEXT_EN = """
USER PROFILE:
{user_profile}

STYLE ADJUSTMENTS:
- Style: {advice_style}
- Risk guidance: {risk_guidance}
"""

# =============================================================================
# REAL USER DATA CONTEXT TEMPLATES
# =============================================================================

USER_FINANCIAL_CONTEXT_VI = '''📊 DỮ LIỆU TÀI CHÍNH THỰC TẾ CỦA NGƯỜI DÙNG:

💰 THU NHẬP & CHI TIÊU THÁNG NÀY:
- Thu nhập: {monthly_income:,.0f} VNĐ
- Chi tiêu: {monthly_expense:,.0f} VNĐ  
- Tiết kiệm được: {savings_amount:,.0f} VNĐ ({savings_rate:.1f}%)

📈 TOP CHI TIÊU THEO DANH MỤC:
{category_breakdown}

💼 TÌNH TRẠNG NGÂN SÁCH:
{budget_status}

🔍 NHẬN XÉT TỰ ĐỘNG:
{insights}

⚠️ QUAN TRỌNG: Hãy sử dụng các CON SỐ CỤ THỂ từ dữ liệu trên trong câu trả lời. 
KHÔNG đưa ra lời khuyên chung chung như "tiết kiệm 20%". 
Thay vào đó, nói cụ thể như "Với thu nhập 15 triệu VNĐ, bạn nên tiết kiệm 3 triệu VNĐ".
'''

USER_FINANCIAL_CONTEXT_EN = '''📊 USER'S ACTUAL FINANCIAL DATA:

💰 THIS MONTH'S INCOME & EXPENSES:
- Income: {monthly_income:,.0f} VND
- Expenses: {monthly_expense:,.0f} VND
- Savings: {savings_amount:,.0f} VND ({savings_rate:.1f}%)

📈 TOP SPENDING CATEGORIES:
{category_breakdown}

💼 BUDGET STATUS:
{budget_status}

🔍 AUTO-GENERATED INSIGHTS:
{insights}

⚠️ IMPORTANT: Use SPECIFIC NUMBERS from the data above in your response.
DO NOT give generic advice like "save 20%".
Instead, be specific like "With income of 15M VND, you should save 3M VND".
'''

NO_FINANCIAL_DATA_VI = """⚠️ Chưa có đủ dữ liệu tài chính của người dùng để cá nhân hóa.
Hãy trả lời dựa trên kiến thức chung và khuyến khích người dùng:
1. Thêm giao dịch thu nhập/chi tiêu để được tư vấn cá nhân hóa
2. Thiết lập ngân sách cho các danh mục chi tiêu
3. Đặt mục tiêu tài chính cụ thể
"""

NO_FINANCIAL_DATA_EN = """⚠️ Not enough financial data available for personalization.
Provide general advice and encourage the user to:
1. Add income/expense transactions for personalized advice
2. Set up budgets for spending categories
3. Define specific financial goals
"""

# =============================================================================
# LANGUAGE DETECTION
# =============================================================================

# Common English indicators for language detection
EN_LANGUAGE_MARKERS = [
    "what", "how", "why", "when", "where", "which", "who",
    "invest", "investment", "saving", "budget", "loan", "credit",
    "money", "finance", "debt", "retire", "retirement", "tax",
    "stock", "bond", "mutual fund", "portfolio", "interest",
    "please", "thank", "could", "would", "should", "can",
    "i want", "i need", "i have", "my", "me", "help"
]

# Common Vietnamese indicators for language detection
VI_LANGUAGE_MARKERS = [
    "là gì", "như thế nào", "tại sao", "khi nào", "ở đâu",
    "đầu tư", "tiết kiệm", "ngân sách", "vay", "tín dụng",
    "tiền", "tài chính", "nợ", "nghỉ hưu", "thuế",
    "cổ phiếu", "trái phiếu", "quỹ", "danh mục", "lãi suất",
    "xin", "cảm ơn", "giúp", "tôi", "của tôi", "muốn", "cần"
]


def detect_language(text: str) -> str:
    """
    Detect language from text using keyword matching.

    Args:
        text: Input text to analyze

    Returns:
        'vi' for Vietnamese, 'en' for English
    """
    text_lower = text.lower()

    en_score = sum(1 for marker in EN_LANGUAGE_MARKERS if marker in text_lower)
    vi_score = sum(1 for marker in VI_LANGUAGE_MARKERS if marker in text_lower)

    # Check for Vietnamese diacritics (very reliable indicator)
    vietnamese_chars = set(
        'àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ')
    has_vietnamese_chars = any(c in vietnamese_chars for c in text_lower)

    if has_vietnamese_chars:
        vi_score += 5  # Strong indicator

    return 'vi' if vi_score >= en_score else 'en'


# =============================================================================
# PROMPT BUILDERS
# =============================================================================

def build_rag_prompt(
    question: str,
    context: str,
    confidence: float = 1.0,
    complexity: str = "normal",
    language: Optional[str] = None,
    user_profile_context: Optional[str] = None
) -> tuple[str, str]:
    """
    Build complete RAG prompt based on confidence, complexity, and language.

    Args:
        question: User's question
        context: Retrieved context from documents
        confidence: Retrieval confidence score (0-1)
        complexity: Query complexity ("normal" or "high")
        language: Language code ("vi" or "en"). Auto-detected if None.
        user_profile_context: Optional personalization context string

    Returns:
        Tuple of (system_prompt, user_prompt)
    """
    # Auto-detect language if not provided
    if language is None:
        language = detect_language(question)

    # Select prompts based on language
    if language == "en":
        system_prompt = RAG_SYSTEM_PROMPT_EN
        user_template = RAG_USER_PROMPT_TEMPLATE_EN
        confidence_low = CONFIDENCE_LOW_PROMPT_EN
        confidence_medium = CONFIDENCE_MEDIUM_PROMPT_EN
        complexity_high = COMPLEXITY_HIGH_PROMPT_EN
    else:
        system_prompt = RAG_SYSTEM_PROMPT_VI
        user_template = RAG_USER_PROMPT_TEMPLATE_VI
        confidence_low = CONFIDENCE_LOW_PROMPT_VI
        confidence_medium = CONFIDENCE_MEDIUM_PROMPT_VI
        complexity_high = COMPLEXITY_HIGH_PROMPT_VI

    # Add personalization context if provided
    if user_profile_context:
        system_prompt += "\n\n" + user_profile_context

    # Add complexity guidance
    if complexity == "high":
        system_prompt += "\n\n" + complexity_high

    # Build user prompt
    user_prompt = user_template.format(
        context=context,
        question=question
    )

    # Add confidence warnings
    if confidence < 0.4:
        user_prompt = confidence_low + "\n\n" + user_prompt
    elif confidence < 0.7:
        user_prompt = confidence_medium + "\n\n" + user_prompt

    return system_prompt, user_prompt


def build_no_context_response(language: Optional[str] = None, question: Optional[str] = None) -> str:
    """
    Return message when no context is found.

    Args:
        language: Language code ("vi" or "en"). Auto-detected if None.
        question: Original question for language detection

    Returns:
        No-context message in appropriate language
    """
    if language is None and question:
        language = detect_language(question)
    elif language is None:
        language = "vi"  # Default to Vietnamese

    return NO_CONTEXT_MESSAGE_EN if language == "en" else NO_CONTEXT_MESSAGE_VI


def build_fallback_response(language: Optional[str] = None) -> str:
    """
    Return fallback message for errors.

    Args:
        language: Language code ("vi" or "en")

    Returns:
        Fallback message in appropriate language
    """
    return FALLBACK_MESSAGE_EN if language == "en" else FALLBACK_MESSAGE_VI


def build_personalization_context(
    user_profile: str,
    advice_style: str,
    risk_guidance: str,
    language: str = "vi"
) -> str:
    """
    Build personalization context block for prompts.

    Args:
        user_profile: User profile summary string
        advice_style: Recommended advice style
        risk_guidance: Risk tolerance guidance
        language: Language code

    Returns:
        Formatted personalization context
    """
    template = PERSONALIZATION_CONTEXT_EN if language == "en" else PERSONALIZATION_CONTEXT_VI
    return template.format(
        user_profile=user_profile,
        advice_style=advice_style,
        risk_guidance=risk_guidance
    )


def build_user_financial_context(
    structured_data: Optional[dict],
    language: str = "vi"
) -> str:
    """
    Build user financial context from structured data for personalized advice.

    Args:
        structured_data: Dict with monthly_income, monthly_expense, savings_rate,
                        top_categories, budget_status, insights
        language: Language code

    Returns:
        Formatted financial context string for inclusion in prompts
    """
    if not structured_data:
        return NO_FINANCIAL_DATA_EN if language == "en" else NO_FINANCIAL_DATA_VI

    monthly_income = structured_data.get("monthly_income", 0)
    monthly_expense = structured_data.get("monthly_expense", 0)
    savings_rate = structured_data.get("savings_rate", 0)
    savings_amount = monthly_income - monthly_expense

    if monthly_income == 0 and monthly_expense == 0:
        return NO_FINANCIAL_DATA_EN if language == "en" else NO_FINANCIAL_DATA_VI

    top_categories = structured_data.get("top_categories", [])
    if top_categories:
        if language == "vi":
            category_lines = [
                f"  • {cat['name']}: {cat['amount']:,.0f} VNĐ ({cat['percentage']:.1f}%)"
                for cat in top_categories[:5]
            ]
        else:
            category_lines = [
                f"  • {cat['name']}: {cat['amount']:,.0f} VND ({cat['percentage']:.1f}%)"
                for cat in top_categories[:5]
            ]
        category_breakdown = "\n".join(category_lines)
    else:
        category_breakdown = "  Chưa có dữ liệu danh mục" if language == "vi" else "  No category data"

    budget_status_data = structured_data.get("budget_status")
    if budget_status_data and budget_status_data.get("total", 0) > 0:
        total = budget_status_data["total"]
        spent = budget_status_data["spent"]
        remaining = budget_status_data["remaining"]
        usage_pct = (spent / total * 100) if total > 0 else 0
        if language == "vi":
            budget_status = f"- Tổng ngân sách: {total:,.0f} VNĐ\n- Đã chi: {spent:,.0f} VNĐ ({usage_pct:.0f}%)\n- Còn lại: {remaining:,.0f} VNĐ"
        else:
            budget_status = f"- Total budget: {total:,.0f} VND\n- Spent: {spent:,.0f} VND ({usage_pct:.0f}%)\n- Remaining: {remaining:,.0f} VND"
    else:
        budget_status = "  Chưa thiết lập ngân sách" if language == "vi" else "  No budget set"

    insights_list = structured_data.get("insights", [])
    if insights_list:
        insights = "\n".join(f"  • {insight}" for insight in insights_list)
    else:
        if language == "vi":
            insights = "  Thêm dữ liệu để có nhận xét chi tiết hơn"
        else:
            insights = "  Add more data for detailed insights"

    template = USER_FINANCIAL_CONTEXT_EN if language == "en" else USER_FINANCIAL_CONTEXT_VI
    return template.format(
        monthly_income=monthly_income,
        monthly_expense=monthly_expense,
        savings_amount=savings_amount,
        savings_rate=savings_rate,
        category_breakdown=category_breakdown,
        budget_status=budget_status,
        insights=insights
    )
