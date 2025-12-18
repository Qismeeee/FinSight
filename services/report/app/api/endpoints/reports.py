from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import date

from app.core.database import get_database
from app.core.auth import get_current_user_id
from app.schemas.report import (
    ExecuteQueryRequest, ReportResponse, ReportListResponse, 
    ReportDetail, ExportFormat, ErrorResponse, ReportType
)
from app.models.report import Report
from app.services.sql_executor import SQLExecutor
from app.utils.export import ReportExporter

router = APIRouter()


@router.post("/execute", response_model=ReportResponse)
async def execute_query(
    request: ExecuteQueryRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Execute confirmed SQL query and generate report"""
    try:
        # Get SQL executor from app state
        from main import app
        sql_executor = getattr(app.state, 'sql_executor', None)
        if not sql_executor:
            sql_executor = SQLExecutor()
        
        # Execute the query and generate report
        result = await sql_executor.execute_query(request, user_id, db)
        return result
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "EXECUTION_FAILED",
                "message": str(e)
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "INTERNAL_ERROR",
                "message": "Failed to execute query",
                "details": {"error": str(e)}
            }
        )


@router.get("", response_model=ReportListResponse)
async def get_reports(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database),
    limit: int = Query(20, le=50, ge=1, description="Number of reports to return"),
    offset: int = Query(0, ge=0, description="Number of reports to skip"),
    report_type: Optional[ReportType] = Query(None, description="Filter by report type"),
    date_from: Optional[date] = Query(None, description="Filter reports from this date"),
    date_to: Optional[date] = Query(None, description="Filter reports to this date")
):
    """Get user's generated reports with filtering"""
    try:
        # Build query
        query = db.query(Report).filter(Report.user_id == user_id)
        
        # Apply filters
        if report_type:
            query = query.filter(Report.report_type == report_type)
        
        if date_from:
            query = query.filter(Report.generated_at >= date_from)
        
        if date_to:
            query = query.filter(Report.generated_at <= date_to)
        
        # Get total count
        total = query.count()
        
        # Apply pagination and get results
        reports = query.order_by(Report.generated_at.desc()).offset(offset).limit(limit).all()
        
        # Convert to response format
        report_summaries = []
        for report in reports:
            timeframe = None
            if report.data_start_date and report.data_end_date:
                timeframe = {
                    "start_date": report.data_start_date.date(),
                    "end_date": report.data_end_date.date()
                }
            
            report_summaries.append({
                "id": str(report.id),
                "title": report.title,
                "report_type": report.report_type,
                "generated_at": report.generated_at,
                "data_timeframe": timeframe,
                "row_count": report.row_count
            })
        
        has_more = (offset + limit) < total
        
        return ReportListResponse(
            reports=report_summaries,
            total=total,
            has_more=has_more
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "FETCH_FAILED",
                "message": "Failed to fetch reports",
                "details": {"error": str(e)}
            }
        )


@router.get("/{report_id}", response_model=ReportDetail)
async def get_report(
    report_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get specific report details"""
    try:
        report = db.query(Report).filter(
            Report.id == report_id,
            Report.user_id == user_id
        ).first()
        
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "REPORT_NOT_FOUND",
                    "message": "Report not found or access denied"
                }
            )
        
        # Prepare timeframe
        timeframe = None
        if report.data_start_date and report.data_end_date:
            timeframe = {
                "start_date": report.data_start_date.date(),
                "end_date": report.data_end_date.date()
            }
        
        # Prepare summary
        summary = None
        if report.summary:
            summary = report.summary
        
        # Prepare chart
        chart = None
        if report.chart_config:
            chart = report.chart_config
        
        return ReportDetail(
            id=str(report.id),
            title=report.title,
            report_type=report.report_type,
            generated_at=report.generated_at,
            data_timeframe=timeframe,
            row_count=report.row_count,
            data=report.data,
            summary=summary,
            chart=chart,
            sql_query=report.sql_query
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "FETCH_FAILED",
                "message": "Failed to fetch report details",
                "details": {"error": str(e)}
            }
        )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Delete report"""
    try:
        report = db.query(Report).filter(
            Report.id == report_id,
            Report.user_id == user_id
        ).first()
        
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "REPORT_NOT_FOUND",
                    "message": "Report not found or access denied"
                }
            )
        
        db.delete(report)
        db.commit()
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "DELETE_FAILED",
                "message": "Failed to delete report",
                "details": {"error": str(e)}
            }
        )


@router.get("/{report_id}/export")
async def export_report(
    report_id: str,
    format: ExportFormat = Query(..., description="Export format"),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Export report in various formats"""
    try:
        report = db.query(Report).filter(
            Report.id == report_id,
            Report.user_id == user_id
        ).first()
        
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "REPORT_NOT_FOUND",
                    "message": "Report not found or access denied"
                }
            )
        
        # Prepare metadata
        metadata = {
            "report_id": str(report.id),
            "title": report.title,
            "report_type": report.report_type.value,
            "generated_at": report.generated_at.isoformat(),
            "row_count": report.row_count
        }
        
        if report.summary:
            metadata["summary"] = report.summary
        
        # Export the report
        exporter = ReportExporter()
        return exporter.export_report(
            report_data=report.data,
            format=format,
            report_title=report.title,
            metadata=metadata
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "EXPORT_FAILED",
                "message": "Failed to export report",
                "details": {"error": str(e)}
            }
        )