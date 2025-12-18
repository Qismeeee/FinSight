from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import uuid

from app.core.database import get_database
from app.core.auth import get_current_user_id
from app.schemas.report import (
    ReportTemplate, TemplateParameters, ReportResponse, ErrorResponse
)
from app.models.report_template import ReportTemplate as ReportTemplateModel
from app.services.sql_executor import SQLExecutor

router = APIRouter()


@router.get("/templates", response_model=List[ReportTemplate])
async def get_templates(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get available report templates"""
    try:
        # Initialize default templates if none exist
        await _ensure_default_templates(db)
        
        templates = db.query(ReportTemplateModel).filter(
            ReportTemplateModel.is_active == "true"
        ).all()
        
        template_list = []
        for template in templates:
            template_list.append(ReportTemplate(
                id=str(template.id),
                name=template.name,
                description=template.description,
                category=template.category.value,
                parameters=template.parameters
            ))
        
        return template_list
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "FETCH_TEMPLATES_FAILED",
                "message": "Failed to fetch report templates",
                "details": {"error": str(e)}
            }
        )


@router.post("/templates/{template_id}/generate", response_model=ReportResponse)
async def generate_from_template(
    template_id: str,
    parameters: TemplateParameters,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Generate report from template"""
    try:
        template = db.query(ReportTemplateModel).filter(
            ReportTemplateModel.id == template_id,
            ReportTemplateModel.is_active == "true"
        ).first()
        
        if not template:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "TEMPLATE_NOT_FOUND",
                    "message": "Template not found or inactive"
                }
            )
        
        # Validate required parameters
        required_params = [p["name"] for p in template.parameters if p.get("required", False)]
        missing_params = [p for p in required_params if p not in parameters.__dict__]
        
        if missing_params:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": "MISSING_PARAMETERS",
                    "message": f"Missing required parameters: {', '.join(missing_params)}"
                }
            )
        
        # Process template SQL with parameters
        processed_sql = _process_template_sql(template.sql_template, parameters.__dict__, str(user_id))
        
        # Create mock execution request
        from app.schemas.report import ExecuteQueryRequest
        from app.models.query_cache import QueryCache
        from datetime import datetime, timedelta
        import secrets
        
        # Create a temporary cache entry for template execution
        cache_entry = QueryCache(
            user_id=user_id,
            query_hash="template_" + template_id,
            sql_query=processed_sql,
            execution_token=secrets.token_urlsafe(32),
            security_analysis={"is_safe": True, "constraints_applied": [], "warnings": []},
            expires_at=datetime.utcnow() + timedelta(minutes=30),
            is_used=False
        )
        
        db.add(cache_entry)
        db.commit()
        
        # Execute using SQL executor
        sql_executor = SQLExecutor()
        execute_request = ExecuteQueryRequest(
            execution_token=cache_entry.execution_token,
            confirmed=True,
            report_title=f"{template.name} Report",
            include_chart=True
        )
        
        result = await sql_executor.execute_query(execute_request, str(user_id), db)
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "TEMPLATE_GENERATION_FAILED",
                "message": "Failed to generate report from template",
                "details": {"error": str(e)}
            }
        )


async def _ensure_default_templates(db: Session):
    """Ensure default templates exist in database"""
    
    # Check if templates already exist
    existing_count = db.query(ReportTemplateModel).count()
    if existing_count > 0:
        return
    
    # Create default templates
    default_templates = [
        {
            "name": "Monthly Spending Analysis",
            "description": "Analyze spending patterns by category for a specific month",
            "category": "spending",
            "sql_template": """
                SELECT c.name as category,
                       SUM(t.amount) as total_amount,
                       COUNT(*) as transaction_count,
                       AVG(t.amount) as avg_amount
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.user_id = '{user_id}'
                  AND t.transaction_type = 'expense'
                  AND DATE_TRUNC('month', t.transaction_date) = '{target_month}'
                GROUP BY c.name
                ORDER BY total_amount DESC
            """,
            "parameters": [
                {
                    "name": "target_month",
                    "type": "date_range",
                    "required": True,
                    "default_value": "2024-09-01"
                }
            ],
            "chart_config": {
                "type": "pie",
                "title": "Monthly Spending by Category"
            }
        },
        {
            "name": "Budget vs Actual Comparison",
            "description": "Compare actual spending against budget for each category",
            "category": "budgeting",
            "sql_template": """
                SELECT c.name as category,
                       b.amount as budget_amount,
                       COALESCE(SUM(t.amount), 0) as actual_amount,
                       (COALESCE(SUM(t.amount), 0) - b.amount) as variance
                FROM budgets b
                JOIN categories c ON b.category_id = c.id
                LEFT JOIN transactions t ON t.category_id = c.id 
                    AND t.user_id = '{user_id}'
                    AND t.transaction_type = 'expense'
                    AND t.transaction_date >= '{start_date}'
                    AND t.transaction_date <= '{end_date}'
                WHERE b.user_id = '{user_id}'
                GROUP BY c.name, b.amount
                ORDER BY variance DESC
            """,
            "parameters": [
                {
                    "name": "start_date",
                    "type": "date_range",
                    "required": True,
                    "default_value": "2024-09-01"
                },
                {
                    "name": "end_date",
                    "type": "date_range",
                    "required": True,
                    "default_value": "2024-09-30"
                }
            ],
            "chart_config": {
                "type": "bar",
                "title": "Budget vs Actual Spending"
            }
        },
        {
            "name": "Top Spending Categories",
            "description": "Identify top spending categories over a time period",
            "category": "spending",
            "sql_template": """
                SELECT c.name as category,
                       SUM(t.amount) as total_amount,
                       COUNT(*) as transaction_count
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.user_id = '{user_id}'
                  AND t.transaction_type = 'expense'
                  AND t.transaction_date >= '{start_date}'
                  AND t.transaction_date <= '{end_date}'
                GROUP BY c.name
                ORDER BY total_amount DESC
                LIMIT {limit}
            """,
            "parameters": [
                {
                    "name": "start_date",
                    "type": "date_range",
                    "required": True,
                    "default_value": "2024-07-01"
                },
                {
                    "name": "end_date",
                    "type": "date_range",
                    "required": True,
                    "default_value": "2024-09-30"
                },
                {
                    "name": "limit",
                    "type": "amount_range",
                    "required": False,
                    "default_value": "10"
                }
            ],
            "chart_config": {
                "type": "bar",
                "title": "Top Spending Categories"
            }
        }
    ]
    
    # Insert templates
    for template_data in default_templates:
        from app.models.report_template import TemplateCategory
        
        template = ReportTemplateModel(
            name=template_data["name"],
            description=template_data["description"],
            category=TemplateCategory(template_data["category"]),
            sql_template=template_data["sql_template"],
            parameters=template_data["parameters"],
            chart_config=template_data.get("chart_config"),
            is_active="true"
        )
        db.add(template)
    
    db.commit()


def _process_template_sql(sql_template: str, parameters: dict, user_id: str) -> str:
    """Process template SQL by replacing parameter placeholders"""
    
    # Add user_id to parameters
    parameters["user_id"] = user_id
    
    # Replace placeholders in SQL template
    processed_sql = sql_template
    for key, value in parameters.items():
        placeholder = f"{{{key}}}"
        if placeholder in processed_sql:
            # Ensure proper quoting for string values
            if isinstance(value, str) and key != "user_id":
                if key in ["start_date", "end_date", "target_month"]:
                    processed_sql = processed_sql.replace(placeholder, f"'{value}'")
                else:
                    processed_sql = processed_sql.replace(placeholder, str(value))
            else:
                processed_sql = processed_sql.replace(placeholder, str(value))
    
    return processed_sql.strip()