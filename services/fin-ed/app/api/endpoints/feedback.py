from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.education import EducationFeedback
from app.models.models import UserFeedback

router = APIRouter()

@router.post("", response_model=dict)
async def submit_feedback(
    feedback: EducationFeedback,
    db: Session = Depends(get_db)
):
    """Submit feedback on education response quality"""
    try:
        feedback_entry = UserFeedback(
            session_id=feedback.session_id,
            rating=feedback.rating,
            helpful=feedback.helpful,
            accuracy_rating=feedback.accuracy_rating,
            citation_quality=feedback.citation_quality,
            comments=feedback.comments
        )
        
        db.add(feedback_entry)
        db.commit()
        
        return {"message": "Feedback submitted for model improvement"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))