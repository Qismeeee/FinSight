from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.core.database import get_database
from app.core.auth import get_current_user_id
from app.schemas.report import NL2SQLRequest, NL2SQLResponse, ErrorResponse
from app.services.nl_processor import NLProcessor

router = APIRouter()


@router.post("/nl2sql", response_model=NL2SQLResponse)
async def convert_nl_to_sql(
    request: NL2SQLRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Convert natural language query to SQL with preview"""
    try:
        # Get NL processor from app state
        from main import app
        nl_processor = getattr(app.state, 'nl_processor', None)
        if not nl_processor:
            nl_processor = NLProcessor()
        
        # Process the natural language query
        result = await nl_processor.process_nl_query(request, user_id, db)
        return result
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "QUERY_VALIDATION_FAILED",
                "message": str(e),
                "query_issues": [
                    {
                        "type": "security_risk",
                        "description": str(e)
                    }
                ]
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "PROCESSING_FAILED", 
                "message": "Failed to process natural language query",
                "details": {"error": str(e)}
            }
        )