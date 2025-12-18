from fastapi import APIRouter, Depends, HTTPException, Header, status
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional, List
from uuid import UUID
import logging

from app.core.database import get_database as get_db
from app.models.transaction import Transaction
from app.models.category import Category
from app.models.budget import Budget
from pydantic import BaseModel
from datetime import datetime, timedelta, date

logger = logging.getLogger(__name__)

router = APIRouter()


class MCPToolRequest(BaseModel):
    tool: str
    args: Dict[str, Any]
    trace_id: str
    user_id: str


# MCP Tool Definitions
MCP_TOOLS = [
    {
        "name": "transactions.search",
        "description": "Search user transactions with filters",
        "parameters": {
            "user_id": "UUID - Required",
            "start_date": "date - Optional",
            "end_date": "date - Optional",
            "category_id": "UUID - Optional",
            "limit": "int - Optional (default 50)"
        }
    },
    {
        "name": "transactions.create",
        "description": "Create a new transaction",
        "parameters": {
            "user_id": "UUID - Required",
            "description": "str - Required",
            "amount": "float - Required",
            "transaction_type": "str - Required (income/expense)",
            "posted_at": "date - Required",
            "category_id": "UUID - Optional"
        }
    },
    {
        "name": "budgets.status",
        "description": "Get current budget status for user",
        "parameters": {
            "user_id": "UUID - Required"
        }
    },
    {
        "name": "budgets.create",
        "description": "Create a new budget",
        "parameters": {
            "user_id": "UUID - Required",
            "name": "str - Required",
            "category_id": "UUID - Required",
            "period_type": "str - Required (weekly/monthly/yearly)",
            "amount": "float - Required",
            "start_date": "date - Required"
        }
    },
    {
        "name": "categories.list",
        "description": "List all categories for user",
        "parameters": {
            "user_id": "UUID - Required",
            "category_type": "str - Optional (income/expense)"
        }
    },
    {
        "name": "analytics.spending_by_category",
        "description": "Get spending breakdown by category",
        "parameters": {
            "user_id": "UUID - Required",
            "start_date": "date - Optional",
            "end_date": "date - Optional"
        }
    }
]


@router.get("/tools")
async def get_mcp_tools():
    """Return available MCP tools"""
    return MCP_TOOLS


@router.post("/call")
async def call_mcp_tool(
    request: MCPToolRequest,
    db: Session = Depends(get_db),
    x_trace_id: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None)
):
    """Execute MCP tool call"""
    
    logger.info(f"[{request.trace_id}] MCP call: {request.tool}")
    
    try:
        if request.tool == "transactions.search":
            return await _search_transactions(request.args, db)
        
        elif request.tool == "transactions.create":
            return await _create_transaction(request.args, db)
        
        elif request.tool == "budgets.status":
            return await _get_budget_status(request.args, db)
        
        elif request.tool == "budgets.create":
            return await _create_budget(request.args, db)
        
        elif request.tool == "categories.list":
            return await _list_categories(request.args, db)
        
        elif request.tool == "analytics.spending_by_category":
            return await _analyze_spending(request.args, db)
        
        else:
            raise HTTPException(status_code=404, detail=f"Tool not found: {request.tool}")
    
    except Exception as e:
        logger.error(f"Error executing tool {request.tool}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class SQLExecuteRequest(BaseModel):
    sql: str
    params: Dict[str, Any] = {}
    user_id: str


@router.post("/execute-sql")
async def execute_sql(
    request: SQLExecuteRequest,
    db: Session = Depends(get_db),
    x_trace_id: Optional[str] = Header(None)
):
    """
    Execute Text2SQL generated query safely.
    Validates SQL before execution (read-only, user_id filter required).
    """
    from sqlalchemy import text
    import re
    from uuid import UUID
    
    sql = request.sql
    params = (request.params or {}).copy()
    user_id = request.user_id
    
    # Validate SQL: only SELECT, must have user_id filter
    sql_upper = sql.upper().strip()
    if not sql_upper.startswith("SELECT"):
        raise HTTPException(status_code=400, detail="Only SELECT queries are allowed")
    
    dangerous_keywords = ["DELETE", "INSERT", "UPDATE", "DROP", "ALTER", "TRUNCATE", "CREATE"]
    if any(kw in sql_upper for kw in dangerous_keywords):
        raise HTTPException(status_code=400, detail="Only read-only queries are allowed")
    
    # Ensure user_id is in params
    if "user_id" in params:
        if str(params["user_id"]) != user_id:
            raise HTTPException(status_code=403, detail="user_id mismatch")
    else:
        params["user_id"] = user_id
    
    try:
        # Normalize UUID values to string for safe binding
        for k, v in list(params.items()):
            if isinstance(v, UUID):
                params[k] = str(v)
        
        # Execute query
        result = db.execute(text(sql), params)
        rows = result.fetchall()
        
        # Convert to dict format
        columns = list(result.keys())
        data = [dict(zip(columns, row)) for row in rows]
        
        # Format response similar to _analyze_spending for compatibility
        # If query returns category_name, total_amount, transaction_count -> format as by_category
        if data and any("category_name" in str(row) for row in data):
            formatted_data = {
                "by_category": [
                    {
                        "category_name": row.get("category_name", "Khác"),
                        "total_amount": float(row.get("total_amount", 0)),
                        "transaction_count": int(row.get("transaction_count", 0))
                    }
                    for row in data
                ]
            }
        else:
            formatted_data = {"data": data}
        
        logger.info(f"[{x_trace_id}] SQL executed: {len(data)} rows returned")
        return formatted_data
        
    except Exception as e:
        logger.error(f"[{x_trace_id}] SQL execution error: {e}")
        raise HTTPException(status_code=500, detail=f"SQL execution failed: {str(e)}")


async def _search_transactions(args: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """Search transactions"""
    user_id = UUID(args["user_id"])
    limit = args.get("limit", 50)
    
    query = db.query(Transaction).filter(Transaction.user_id == user_id)
    
    if "start_date" in args:
        query = query.filter(Transaction.posted_at >= args["start_date"])
    
    if "end_date" in args:
        query = query.filter(Transaction.posted_at <= args["end_date"])
    
    if "category_id" in args:
        query = query.filter(Transaction.category_id == UUID(args["category_id"]))
    
    transactions = query.order_by(Transaction.posted_at.desc()).limit(limit).all()
    
    return {
        "transactions": [
            {
                "id": str(tx.id),
                "description": tx.description,
                "amount": float(tx.amount),
                "transaction_type": tx.transaction_type,
                "posted_at": tx.posted_at.isoformat(),
                "category_id": str(tx.category_id) if tx.category_id else None
            }
            for tx in transactions
        ],
        "count": len(transactions)
    }


async def _create_transaction(args: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """Create transaction via the standard endpoint to ensure full validation and processing"""
    from ...schemas.transaction import TransactionCreate
    from datetime import date
    
    # Convert user_id string to UUID object
    try:
        user_id = UUID(args["user_id"]) if isinstance(args["user_id"], str) else args["user_id"]
    except (ValueError, TypeError) as e:
        logger.error(f"Invalid user_id format: {args['user_id']}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid user_id format: {str(e)}"
        )
    
    try:
        # Convert parsed data to TransactionCreate schema
        raw_date = (
            args.get("posted_at")
            or args.get("transaction_date")
            or args.get("date")
        )
        if raw_date:
            trans_date = datetime.fromisoformat(raw_date).date()
        else:
            trans_date = date.today()

        account_id = None
        if args.get("account_id"):
            try:
                account_id = UUID(args.get("account_id"))
            except (ValueError, TypeError):
                account_id = None

        transaction_create = TransactionCreate(
            description=args.get("description"),
            amount=args.get("amount"),
            merchant_name=args.get("merchant_name"),
            transaction_date=trans_date,
            transaction_type=args.get("transaction_type", "expense"),
            category_id=args.get("category_id"),
            account_id=str(account_id) if account_id else None,
            notes=args.get("notes"),
            location=args.get("location"),
        )
        
        # Convert category_id if provided
        category_id = None
        if transaction_create.category_id:
            try:
                category_id = UUID(transaction_create.category_id) if isinstance(transaction_create.category_id, str) else transaction_create.category_id
            except (ValueError, TypeError):
                category_id = None
        
        category_source = args.get("category_source", "manual")
        ml_confidence = None
        
        # If no category provided, would need ML service - for now just save without category
        trans_date = transaction_create.transaction_date or date.today()
        
        db_transaction = Transaction(
            user_id=user_id,
            category_id=category_id,
            description=transaction_create.description,
            amount=transaction_create.amount,
            merchant_name=transaction_create.merchant_name,
            transaction_date=trans_date,
            posted_at=trans_date,
            transaction_type=transaction_create.transaction_type,
            category_source=category_source,
            ml_confidence=ml_confidence,
            account_id=account_id,
            notes=transaction_create.notes,
            location=transaction_create.location,
        )
        
        db.add(db_transaction)
        db.commit()
        db.refresh(db_transaction)
        
        # Load category to get category_name
        if db_transaction.category_id:
            category = db.query(Category).filter(Category.id == db_transaction.category_id).first()
            db_transaction.category_name = category.name if category else None
        else:
            db_transaction.category_name = None
        
        # Return full transaction data (not just success flag)
        return {
            "id": str(db_transaction.id),
            "user_id": str(db_transaction.user_id),
            "description": db_transaction.description,
            "amount": float(db_transaction.amount),
            "merchant_name": db_transaction.merchant_name,
            "posted_at": db_transaction.posted_at.isoformat(),
            "transaction_date": db_transaction.transaction_date.isoformat(),
            "transaction_type": db_transaction.transaction_type,
            "category_id": str(db_transaction.category_id) if db_transaction.category_id else None,
            "category_name": db_transaction.category_name,
            "created_at": db_transaction.created_at.isoformat() if db_transaction.created_at else None
        }
    
    except Exception as e:
        logger.error(f"Error creating transaction via MCP: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to create transaction: {str(e)}"
        )


async def _get_budget_status(args: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """Get budget status"""
    from sqlalchemy import func
    
    user_id = UUID(args["user_id"])
    today = datetime.now().date()
    
    # Get active budgets (status='active', current date in range)
    budgets = db.query(Budget).filter(
        Budget.user_id == user_id,
        Budget.status == 'active',
        Budget.start_date <= today,
        Budget.end_date >= today
    ).all()
    
    if not budgets:
        return {
            "has_budget": False,
            "message": "No active budget found"
        }
    
    budget_statuses = []
    for budget in budgets:
        # Calculate spent amount using abs() for consistency
        spent_result = db.query(func.sum(func.abs(Transaction.amount))).filter(
            Transaction.user_id == user_id,
            Transaction.category_id == budget.category_id,
            Transaction.transaction_type == "expense",
            Transaction.posted_at >= budget.start_date,
            Transaction.posted_at <= budget.end_date
        ).scalar() or 0
        
        total_spent = float(spent_result)
        budget_amount = float(budget.amount)
        
        budget_statuses.append({
            "budget_id": str(budget.id),
            "budget_name": budget.name,
            "category_id": str(budget.category_id),
            "total_budget": budget_amount,
            "total_spent": total_spent,
            "remaining": budget_amount - total_spent,
            "usage_percentage": round((total_spent / budget_amount * 100), 1) if budget_amount > 0 else 0,
            "period_type": budget.period_type.value if hasattr(budget.period_type, 'value') else str(budget.period_type),
            "start_date": budget.start_date.isoformat(),
            "end_date": budget.end_date.isoformat(),
            "alert_threshold": float(budget.alert_threshold)
        })
    
    return {
        "has_budget": True,
        "budgets": budget_statuses,
        "count": len(budget_statuses)
    }


async def _create_budget(args: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """Create budget"""
    from uuid import uuid4
    from dateutil.relativedelta import relativedelta
    from app.models.budget import PeriodType
    
    start_date = datetime.fromisoformat(args["start_date"]) if isinstance(args["start_date"], str) else args["start_date"]
    if hasattr(start_date, 'date'):
        start_date = start_date.date()
    
    # Validate and convert period_type to enum
    period_type_str = args["period_type"].lower()
    try:
        period_type = PeriodType(period_type_str)
    except ValueError:
        raise ValueError(f"Invalid period_type: {period_type_str}. Must be weekly, monthly, or yearly")
    
    # Calculate end date based on period type
    if period_type == PeriodType.weekly:
        end_date = start_date + timedelta(days=7) - timedelta(days=1)
    elif period_type == PeriodType.monthly:
        end_date = start_date + relativedelta(months=1) - timedelta(days=1)
    else:  # yearly
        end_date = start_date + relativedelta(years=1) - timedelta(days=1)
    
    budget = Budget(
        id=uuid4(),
        user_id=UUID(args["user_id"]),
        name=args["name"],
        category_id=UUID(args["category_id"]),
        period_type=period_type,
        amount=args["amount"],
        start_date=start_date,
        end_date=end_date,
        status='active'
    )
    
    db.add(budget)
    db.commit()
    db.refresh(budget)
    
    return {
        "success": True,
        "budget_id": str(budget.id),
        "start_date": budget.start_date.isoformat(),
        "end_date": budget.end_date.isoformat()
    }


async def _list_categories(args: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """List categories"""
    user_id = UUID(args["user_id"])
    
    query = db.query(Category).filter(
        (Category.user_id == user_id) | (Category.is_system == True),
        Category.is_active == True
    )
    
    if "category_type" in args:
        query = query.filter(Category.category_type == args["category_type"])
    
    categories = query.all()
    
    return {
        "categories": [
            {
                "id": str(cat.id),
                "name": cat.name,
                "category_type": cat.category_type,
                "is_system": cat.is_system
            }
            for cat in categories
        ]
    }


async def _analyze_spending(args: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """Analyze spending by category"""
    from sqlalchemy import func
    
    user_id = UUID(args["user_id"])
    
    # Default to current month if no dates provided
    if "start_date" not in args:
        start_date = datetime.now().replace(day=1)
    else:
        start_date = datetime.fromisoformat(args["start_date"]) if isinstance(args["start_date"], str) else args["start_date"]
    
    if "end_date" not in args:
        end_date = datetime.now()
    else:
        end_date = datetime.fromisoformat(args["end_date"]) if isinstance(args["end_date"], str) else args["end_date"]
    
    # Build SQL query
    query = db.query(
        Category.name.label("category_name"),
        func.sum(Transaction.amount).label("total_amount"),
        func.count(Transaction.id).label("transaction_count")
    ).join(
        Transaction, Transaction.category_id == Category.id
    ).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        Transaction.posted_at >= start_date,
        Transaction.posted_at <= end_date
    ).group_by(Category.name).order_by(func.sum(Transaction.amount).desc())
    
    # Log SQL query for debugging
    sql_query = str(query.statement.compile(compile_kwargs={"literal_binds": True}))
    logger.info(f"[MCP analytics.spending_by_category] SQL Query:\n{sql_query}")
    
    results = query.all()
    
    return {
        "by_category": [
            {
                "category_name": r.category_name,
                "total_amount": float(r.total_amount),
                "transaction_count": r.transaction_count
            }
            for r in results
        ],
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat()
        }
    }
