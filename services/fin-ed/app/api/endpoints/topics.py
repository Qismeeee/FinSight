from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List

from app.core.database import get_db
from app.models.models import EducationalContent as ContentModel, QueryLog
from app.schemas.education import EducationTopic

router = APIRouter()

@router.get("", response_model=List[EducationTopic])
async def get_popular_topics(
    db: Session = Depends(get_db)
):
    """Get popular financial education topics"""
    try:
        # Get topic popularity from query logs and content counts
        topics_data = [
            {
                "name": "Retirement Planning",
                "category": "retirement",
                "description": "IRAs, 401(k)s, pension plans, and retirement strategies"
            },
            {
                "name": "Budgeting Basics",
                "category": "budgeting", 
                "description": "Budget creation, expense tracking, and money management"
            },
            {
                "name": "Investment Fundamentals",
                "category": "investing",
                "description": "Stocks, bonds, mutual funds, and investment strategies"
            },
            {
                "name": "Credit Management",
                "category": "credit",
                "description": "Credit scores, credit cards, and credit repair"
            },
            {
                "name": "Debt Management",
                "category": "debt",
                "description": "Debt consolidation, payoff strategies, and debt counseling"
            },
            {
                "name": "Saving Strategies",
                "category": "saving",
                "description": "Emergency funds, savings accounts, and financial goals"
            },
            {
                "name": "Tax Planning",
                "category": "taxes",
                "description": "Tax deductions, tax-advantaged accounts, and tax strategies"
            },
            {
                "name": "Insurance Basics",
                "category": "insurance",
                "description": "Health, life, auto, and home insurance fundamentals"
            }
        ]
        
        topics = []
        for topic_data in topics_data:
            # Count content for this category
            content_count = db.query(ContentModel).filter(
                ContentModel.category == topic_data["category"]
            ).count()
            
            # Calculate popularity score (simplified - could be based on query frequency)
            popularity_score = min(1.0, content_count / 10.0)  # Normalize to 0-1
            
            topics.append(EducationTopic(
                name=topic_data["name"],
                category=topic_data["category"],
                popularity_score=popularity_score,
                content_count=content_count,
                description=topic_data["description"]
            ))
        
        # Sort by popularity
        topics.sort(key=lambda x: x.popularity_score, reverse=True)
        
        return topics
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))