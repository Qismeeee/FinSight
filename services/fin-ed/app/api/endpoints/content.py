from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
import uuid

from app.core.database import get_db
from app.models.models import EducationalContent as ContentModel
from app.schemas.education import EducationalContent, EducationalContentDetail

router = APIRouter()

@router.get("", response_model=dict)
async def browse_content(
    category: Optional[str] = Query(None, pattern="^(budgeting|investing|saving|debt|insurance|taxes|credit|retirement)$"),
    search: Optional[str] = Query(None),
    limit: int = Query(20, le=50),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Browse financial education content"""
    try:
        query = db.query(ContentModel)
        
        if category:
            query = query.filter(ContentModel.category == category)
        
        if search:
            query = query.filter(
                func.lower(ContentModel.title).contains(search.lower()) |
                func.lower(ContentModel.summary).contains(search.lower()) |
                func.lower(ContentModel.content).contains(search.lower())
            )
        
        total = query.count()
        content = query.order_by(desc(ContentModel.created_at)).offset(offset).limit(limit).all()
        
        return {
            "content": [
                EducationalContent(
                    id=str(item.id),
                    title=item.title,
                    category=item.category,
                    summary=item.summary or item.content[:200] + "...",
                    author=item.author or "Unknown",
                    source_citation=item.source_citation,
                    publication_date=item.publication_date.isoformat() if item.publication_date else None,
                    is_verified=item.is_verified,
                    created_at=item.created_at
                ) for item in content
            ],
            "total": total,
            "has_more": offset + limit < total
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{content_id}", response_model=EducationalContentDetail)
async def get_content(
    content_id: str,
    db: Session = Depends(get_db)
):
    """Get specific educational content"""
    try:
        content = db.query(ContentModel).filter(ContentModel.id == content_id).first()
        
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")
        
        # Increment view count
        content.view_count += 1
        db.commit()
        
        # Get related content (same category, different content)
        related = db.query(ContentModel).filter(
            ContentModel.category == content.category,
            ContentModel.id != content.id
        ).limit(3).all()
        
        return EducationalContentDetail(
            id=str(content.id),
            title=content.title,
            content=content.content,
            category=content.category,
            summary=content.summary or content.content[:200] + "...",
            author=content.author or "Unknown",
            source_citation=content.source_citation,
            publication_date=content.publication_date.isoformat() if content.publication_date else None,
            is_verified=content.is_verified,
            created_at=content.created_at,
            view_count=content.view_count,
            average_rating=content.average_rating,
            related_content=[
                EducationalContent(
                    id=str(item.id),
                    title=item.title,
                    category=item.category,
                    summary=item.summary or item.content[:200] + "...",
                    author=item.author or "Unknown",
                    source_citation=item.source_citation,
                    publication_date=item.publication_date.isoformat() if item.publication_date else None,
                    is_verified=item.is_verified,
                    created_at=item.created_at
                ) for item in related
            ]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))