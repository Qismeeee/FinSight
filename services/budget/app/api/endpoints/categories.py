from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import List, Optional
import json
import uuid

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...core.config import settings
from ...models.category import Category
from ...models.category_correction import CategoryCorrection
from ...schemas.category import (
    Category as CategorySchema,
    CategoryCreate,
    TransactionPredict,
    CategoryPrediction,
    CategoryCorrection as CategoryCorrectionSchema,
    ErrorResponse
)

router = APIRouter()


@router.get("/", response_model=List[CategorySchema])
async def get_categories(
    include_system: bool = True,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get all spending categories"""
    # Filter by user's categories and system categories
    query = db.query(Category).filter(
        (Category.user_id == user_id) | (Category.is_system_category == True)
    )
    
    if not include_system:
        query = query.filter(Category.is_system_category == False)
    
    categories = query.all()
    return categories


@router.post("/", response_model=CategorySchema, status_code=status.HTTP_201_CREATED)
async def create_category(
    category: CategoryCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create custom spending category"""
    # NOTE: user_id is validated by JWT auth middleware (get_current_user_id).
    # No direct database access to auth.users table - microservice boundary.
    # If user validation fails, auth service returns 401 at token validation time.
    
    # Check if category name already exists for this user
    existing = db.query(Category).filter(
        Category.name == category.name,
        Category.user_id == user_id,
        Category.is_system_category == False
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category with this name already exists"
        )
    
    # 3) Create new category with required fields
    db_category = Category(
        name=category.name,
        parent_category_id=category.parent_category_id,
        color=category.color,
        icon=category.icon,
        is_system_category=False,
        user_id=user_id,
        category_type=getattr(category, "category_type", None) or "expense"  # Ensure NOT NULL
    )
    
    db.add(db_category)
    db.commit()
    db.refresh(db_category)
    
    return db_category


@router.post("/predict", response_model=CategoryPrediction)
async def predict_category(
    transaction: TransactionPredict,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Predict transaction category using LLM-based classification.
    
    Supports Vietnamese and English transaction descriptions.
    Returns the best matching category with confidence score.
    """
    import httpx
    import json
    import logging
    
    logger = logging.getLogger(__name__)
    
    # Get user's categories (system + custom)
    categories = db.query(Category).filter(
        (Category.user_id == user_id) | (Category.is_system_category == True)
    ).all()
    
    if not categories:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No categories available for prediction"
        )
    
    # Build category list for LLM
    category_list = [{"id": str(c.id), "name": c.name} for c in categories]
    category_names = [c.name for c in categories]
    
    # Build LLM prompt
    system_prompt = f"""Bạn là hệ thống phân loại giao dịch tài chính.
Phân loại mô tả giao dịch vào MỘT trong các danh mục sau:
{json.dumps(category_names, ensure_ascii=False)}

Trả về JSON với format:
{{"category_name": "<tên danh mục chính xác>", "confidence": <0.0-1.0>, "alternatives": ["<danh mục 2>", "<danh mục 3>"]}}

Nếu không chắc chắn, chọn danh mục phù hợp nhất với confidence thấp."""

    user_prompt = f"Mô tả giao dịch: {transaction.description}"
    if hasattr(transaction, 'amount') and transaction.amount:
        user_prompt += f"\nSố tiền: {transaction.amount:,.0f} VND"
    if hasattr(transaction, 'merchant') and transaction.merchant:
        user_prompt += f"\nNơi giao dịch: {transaction.merchant}"
    
    try:
        # Call fin-ed LLM service
        fined_url = f"{settings.FINED_SERVICE_URL}/api/v1/chat"
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                fined_url,
                json={
                    "message": f"{system_prompt}\n\n{user_prompt}",
                    "context": "category_prediction"
                }
            )
            
            if response.status_code == 200:
                result = response.json()
                answer = result.get("response", "")
                
                # Parse JSON from response
                try:
                    # Extract JSON from response
                    if "```" in answer:
                        json_str = answer.split("```")[1]
                        if json_str.startswith("json"):
                            json_str = json_str[4:]
                    else:
                        json_str = answer
                    
                    parsed = json.loads(json_str.strip())
                    predicted_name = parsed.get("category_name", "")
                    confidence = float(parsed.get("confidence", 0.5))
                    alternatives = parsed.get("alternatives", [])
                    
                    # Find matching category
                    matched_cat = next(
                        (c for c in categories if c.name.lower() == predicted_name.lower()),
                        None
                    )
                    
                    if matched_cat:
                        # Build alternative predictions
                        alt_predictions = []
                        for alt_name in alternatives[:2]:
                            alt_cat = next(
                                (c for c in categories if c.name.lower() == alt_name.lower()),
                                None
                            )
                            if alt_cat:
                                alt_predictions.append({
                                    "category_id": str(alt_cat.id),
                                    "category_name": alt_cat.name,
                                    "confidence_score": max(0.3, confidence - 0.2)
                                })
                        
                        logger.info(f"Predicted category '{predicted_name}' for: {transaction.description[:50]}")
                        
                        return CategoryPrediction(
                            category_id=str(matched_cat.id),
                            category_name=matched_cat.name,
                            confidence_score=min(1.0, max(0.0, confidence)),
                            alternative_predictions=alt_predictions
                        )
                        
                except (json.JSONDecodeError, ValueError, KeyError) as e:
                    logger.warning(f"LLM response parse error: {e}")
    
    except httpx.RequestError as e:
        logger.warning(f"LLM service unavailable: {e}")
    except Exception as e:
        logger.error(f"Category prediction error: {e}")
    
    # Fallback: Simple keyword matching for Vietnamese
    description = transaction.description.lower()
    
    keyword_categories = {
        "food": ["ăn", "nhà hàng", "quán", "cơm", "phở", "cafe", "coffee", "restaurant", "grab food", "now", "bếp"],
        "transport": ["xăng", "grab", "taxi", "xe", "gojek", "be", "fuel", "uber", "bus", "tàu"],
        "utilities": ["điện", "nước", "gas", "internet", "wifi", "vnpt", "fpt", "viettel"],
        "shopping": ["mua", "shop", "lazada", "shopee", "tiki", "sendo", "amazon"],
        "entertainment": ["phim", "game", "netflix", "spotify", "music", "giải trí"],
        "healthcare": ["thuốc", "bệnh viện", "khám", "doctor", "pharmacy", "y tế"]
    }
    
    best_match = None
    best_score = 0
    
    for category_type, keywords in keyword_categories.items():
        match_count = sum(1 for kw in keywords if kw in description)
        if match_count > best_score:
            best_score = match_count
            matched_cat = next(
                (c for c in categories if category_type in c.name.lower()),
                None
            )
            if matched_cat:
                best_match = matched_cat
    
    if best_match:
        return CategoryPrediction(
            category_id=str(best_match.id),
            category_name=best_match.name,
            confidence_score=min(0.7, 0.4 + best_score * 0.1),
            alternative_predictions=[]
        )
    
    # Last resort: return most common expense category or first one
    expense_cat = next(
        (c for c in categories if c.category_type == "expense"),
        categories[0]
    )
    
    return CategoryPrediction(
        category_id=str(expense_cat.id),
        category_name=expense_cat.name,
        confidence_score=0.3,
        alternative_predictions=[]
    )


@router.post("/corrections")
async def submit_correction(
    correction: CategoryCorrectionSchema,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Submit category correction for ML model improvement with online learning"""
    import logging
    import asyncio
    
    logger = logging.getLogger(__name__)
    
    # Validate that both categories exist
    predicted_cat = db.query(Category).filter(
        Category.id == correction.predicted_category_id
    ).first()
    
    correct_cat = db.query(Category).filter(
        Category.id == correction.correct_category_id
    ).first()
    
    if not predicted_cat or not correct_cat:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid category IDs"
        )
    
    # Record correction using CategoryPredictor helper (centralized) or DB fallback
    predictor = getattr(request.app.state, 'category_predictor', None)
    
    correction_payload = {
        "user_id": user_id,
        "transaction_data": correction.transaction_data.dict(),
        "predicted_category_id": str(correction.predicted_category_id),
        "correct_category_id": str(correction.correct_category_id),
        "confidence_score": correction.confidence_score,
    }
    
    if predictor:
        predictor.record_correction(correction_payload)
        logger.info(f"Correction recorded via CategoryPredictor for user {user_id}")
    else:
        logger.warning("CategoryPredictor not initialized; recording correction via direct DB")
        db_correction = CategoryCorrection(
            user_id=user_id,
            transaction_data=correction.transaction_data.json(),
            predicted_category_id=correction.predicted_category_id,
            correct_category_id=correction.correct_category_id,
            confidence_score=correction.confidence_score
        )
        db.add(db_correction)
        db.commit()
    
    # Check if we should trigger retraining
    correction_count = db.query(CategoryCorrection).filter(
        CategoryCorrection.is_processed == False
    ).count()
    
    model_retrain_scheduled = False
    retrain_threshold = 10
    
    if correction_count >= retrain_threshold:
        predictor = getattr(request.app.state, 'category_predictor', None)
        if predictor:
            try:
                asyncio.create_task(_retrain_model_background(predictor, db, logger))
                model_retrain_scheduled = True
                logger.info(f"Scheduled model retraining with {correction_count} corrections")
            except Exception as e:
                logger.error(f"Failed to schedule model retraining: {e}")
    
    return {
        "message": "Correction submitted for model training",
        "model_retrain_scheduled": model_retrain_scheduled,
        "corrections_pending": correction_count,
        "retrain_threshold": retrain_threshold
    }


async def _retrain_model_background(predictor, db: Session, logger):
    """Background task to retrain ML model and mark corrections as processed"""
    try:
        await predictor.train_model()
        
        db.query(CategoryCorrection).filter(
            CategoryCorrection.is_processed == False
        ).update({CategoryCorrection.is_processed: True})
        db.commit()
        
        logger.info("Model retrained successfully, corrections marked as processed")
    except Exception as e:
        logger.error(f"Background retraining failed: {e}")