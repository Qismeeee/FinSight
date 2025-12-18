from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import List, Optional
from datetime import date, datetime, timedelta
from decimal import Decimal
import uuid
import logging

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.transaction import Transaction
from ...models.category import Category
from ...schemas.transaction import (
    TransactionCreate, TransactionUpdate, TransactionResponse,
    TransactionListResponse, TransactionBulkCreate,
    TransactionBulkError, TransactionBulkResult
)
from ...schemas.category import TransactionPredict
from .budgets import validate_category_access

router = APIRouter()
logger = logging.getLogger(__name__)


async def _auto_categorize_transaction(
    request: Request,
    description: str,
    amount: float,
    merchant_name: Optional[str] = None
) -> tuple[Optional[str], Optional[float]]:
    """
    Auto-categorize a transaction using ML predictor.
    Returns (category_id, confidence) or (None, None) if prediction fails.
    """
    try:
        predictor = getattr(request.app.state, 'category_predictor', None)
        if not predictor or not predictor.is_trained:
            return None, None

        transaction_data = TransactionPredict(
            description=description,
            amount=amount,
            merchant_name=merchant_name
        )

        prediction = predictor.predict_category(transaction_data)
        if prediction and prediction.confidence_score >= 0.3:
            logger.info(
                f"ML auto-categorized '{description[:30]}...' -> {prediction.category_name} ({prediction.confidence_score:.2f})")
            return prediction.category_id, prediction.confidence_score

    except Exception as e:
        logger.warning(f"ML auto-categorization failed: {e}")

    return None, None


@router.post("/", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    transaction: TransactionCreate,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Create a new transaction with auto-categorization if no category provided.

    AMOUNT CONVENTION:
    - All amounts must be POSITIVE (e.g., 5000000 for 5M VND)
    - transaction_type field distinguishes: 'income', 'expense', 'transfer'
    """

    if transaction.amount is None or float(transaction.amount) <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Amount must be a positive number"
        )

    transaction_type = transaction.transaction_type or 'expense'

    category_id = transaction.category_id
    category_source = 'manual'
    ml_confidence = None

    if category_id:
        validate_category_access(category_id, user_id, db)
    else:
        predicted_id, confidence = await _auto_categorize_transaction(
            request,
            transaction.description,
            transaction.amount,
            transaction.merchant_name
        )
        if predicted_id:
            category_id = predicted_id
            category_source = 'ml'
            ml_confidence = confidence

    # Default transaction_date to today if not provided
    trans_date = transaction.transaction_date or date.today()

    # Check budget hard limit enforcement for expense transactions
    if transaction_type == 'expense' and category_id:
        from ...models.budget import Budget
        from sqlalchemy import func

        # Find active budgets for this category that cover the transaction date
        active_budgets = db.query(Budget).filter(
            Budget.user_id == user_id,
            Budget.category_id == category_id,
            Budget.status == 'active',
            Budget.start_date <= trans_date,
            Budget.end_date >= trans_date,
            Budget.is_hard_limit == True  # Only check hard limits
        ).all()

        for budget in active_budgets:
            # Calculate current spending for this budget period
            date_expr = func.coalesce(
                Transaction.transaction_date,
                func.date(Transaction.posted_at),
                func.date(Transaction.created_at),
            )

            current_spent = db.query(func.coalesce(func.sum(Transaction.amount), Decimal("0"))).filter(
                Transaction.category_id == category_id,
                Transaction.user_id == user_id,
                Transaction.transaction_type == "expense",
                date_expr >= budget.start_date,
                date_expr <= budget.end_date,
                Transaction.id != None  # Exclude current transaction
            ).scalar() or Decimal("0")

            # Check if adding this transaction would exceed budget
            new_total = current_spent + Decimal(str(transaction.amount))
            if new_total > budget.amount:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": "budget_exceeded",
                        "message": f"Transaction would exceed hard budget limit for '{budget.name}'. "
                        f"Budget: {float(budget.amount):,.0f} VND, "
                        f"Current spent: {float(current_spent):,.0f} VND, "
                        f"After transaction: {float(new_total):,.0f} VND.",
                        "budget_id": str(budget.id),
                        "budget_name": budget.name,
                        "budget_limit": float(budget.amount),
                        "current_spent": float(current_spent),
                        "transaction_amount": float(transaction.amount),
                        "would_exceed_by": float(new_total - budget.amount)
                    }
                )

    db_transaction = Transaction(
        user_id=user_id,
        category_id=category_id,
        description=transaction.description,
        amount=transaction.amount,
        merchant_name=transaction.merchant_name,
        transaction_date=trans_date,
        posted_at=trans_date,
        transaction_type=transaction_type,
        category_source=category_source,
        ml_confidence=ml_confidence
    )

    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)

    # Load category to get category_name
    if db_transaction.category_id:
        category = db.query(Category).filter(
            Category.id == db_transaction.category_id).first()
        db_transaction.category_name = category.name if category else None
    else:
        db_transaction.category_name = None

    return db_transaction


@router.post("/bulk", response_model=TransactionBulkResult)
async def create_transactions_bulk(
    transactions: TransactionBulkCreate,
    request: Request,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Bulk create transactions with auto-categorization"""

    created_transactions = []
    failed_transactions = []

    for index, transaction_data in enumerate(transactions.transactions):
        if transaction_data.amount is None or float(transaction_data.amount) <= 0:
            failed_transactions.append(TransactionBulkError(
                index=index,
                reason="Amount must be a positive number"
            ))
            continue

        transaction_type = transaction_data.transaction_type or 'expense'

        category_id = transaction_data.category_id
        category_source = 'manual'
        ml_confidence = None

        if category_id:
            try:
                validate_category_access(category_id, user_id, db)
            except HTTPException as e:
                failed_transactions.append(TransactionBulkError(
                    index=index,
                    reason=f"Invalid or unauthorized category: {e.detail}"
                ))
                continue
        else:
            predicted_id, confidence = await _auto_categorize_transaction(
                request,
                transaction_data.description,
                transaction_data.amount,
                transaction_data.merchant_name
            )
            if predicted_id:
                category_id = predicted_id
                category_source = 'ml'
                ml_confidence = confidence

        db_transaction = Transaction(
            user_id=user_id,
            category_id=category_id,
            description=transaction_data.description,
            amount=transaction_data.amount,
            merchant_name=transaction_data.merchant_name,
            transaction_date=transaction_data.transaction_date,
            posted_at=transaction_data.transaction_date,
            transaction_type=transaction_type,
            category_source=category_source,
            ml_confidence=ml_confidence
        )

        db.add(db_transaction)
        created_transactions.append(db_transaction)

    db.commit()
    for tx in created_transactions:
        db.refresh(tx)

    return TransactionBulkResult(
        created=created_transactions,
        failed=failed_transactions,
        total_submitted=len(transactions.transactions),
        total_created=len(created_transactions),
        total_failed=len(failed_transactions)
    )


@router.get("/", response_model=TransactionListResponse)
def get_transactions(
    user_id: str = Depends(get_current_user_id),
    skip: int = Query(0, ge=0, description="Number of transactions to skip"),
    limit: int = Query(100, ge=1, le=500,
                       description="Number of transactions to return"),
    category_id: Optional[str] = Query(
        None, description="Filter by category ID"),
    transaction_type: Optional[str] = Query(
        None, description="Filter by transaction type: income, expense, transfer"),
    start_date: Optional[date] = Query(
        None, description="Filter transactions from this date"),
    end_date: Optional[date] = Query(
        None, description="Filter transactions to this date"),
    search: Optional[str] = Query(
        None, description="Search in description or merchant name"),
    db: Session = Depends(get_database)
):
    """Get user transactions with filtering and pagination"""

    query = db.query(Transaction).options(joinedload(
        Transaction.category)).filter(Transaction.user_id == user_id)

    # Apply filters
    if category_id:
        query = query.filter(Transaction.category_id == category_id)

    if transaction_type:
        query = query.filter(Transaction.transaction_type == transaction_type)

    if start_date:
        query = query.filter(Transaction.transaction_date >= start_date)

    if end_date:
        query = query.filter(Transaction.transaction_date <= end_date)

    if search:
        # Enhanced search: support exact phrase ("...") and negation (-term)
        search_terms = search.strip()
        exact_phrase = None
        include_terms = []
        exclude_terms = []

        # Extract exact phrases (quoted strings)
        import re
        exact_matches = re.findall(r'"([^"]+)"', search_terms)
        if exact_matches:
            exact_phrase = exact_matches[0]
            search_terms = re.sub(r'"[^"]+"', '', search_terms)

        # Extract negation terms (starting with -)
        parts = search_terms.split()
        for part in parts:
            part = part.strip()
            if part.startswith('-') and len(part) > 1:
                exclude_terms.append(part[1:])
            elif part:
                include_terms.append(part)

        # Build search filters
        search_filters = []

        if exact_phrase:
            # Exact phrase match
            search_filters.append(
                (Transaction.description.ilike(f"%{exact_phrase}%")) |
                (Transaction.merchant_name.ilike(f"%{exact_phrase}%"))
            )

        if include_terms:
            # All include terms must match (AND logic)
            for term in include_terms:
                term_filter = f"%{term}%"
                search_filters.append(
                    (Transaction.description.ilike(term_filter)) |
                    (Transaction.merchant_name.ilike(term_filter))
                )

        if search_filters:
            # Combine with AND
            combined_filter = search_filters[0]
            for f in search_filters[1:]:
                combined_filter = combined_filter & f
            query = query.filter(combined_filter)

        # Exclude terms (NOT logic)
        if exclude_terms:
            for term in exclude_terms:
                term_filter = f"%{term}%"
                query = query.filter(
                    ~(Transaction.description.ilike(term_filter)) &
                    ~(Transaction.merchant_name.ilike(term_filter))
                )

    # Get total count
    total = query.count()

    # Apply pagination and order
    transactions = query.order_by(
        Transaction.transaction_date.desc()).offset(skip).limit(limit).all()

    # Populate category_name for each transaction
    transactions_with_category = []
    for trans in transactions:
        try:
            # Safe access to category - may be None if auto-categorization pending
            category_name = None
            if trans.category:
                category_name = trans.category.name

            # Ensure date fields are always populated for Pydantic
            posted_at = trans.posted_at or (
                trans.created_at.date() if trans.created_at else None)
            trans_date = trans.transaction_date or posted_at

            trans_dict = {
                'id': str(trans.id),
                'user_id': str(trans.user_id),
                'category_id': str(trans.category_id) if trans.category_id else None,
                'account_id': str(trans.account_id) if trans.account_id else None,
                'description': trans.description,
                'merchant_name': trans.merchant_name,
                'amount': float(trans.amount),
                'transaction_type': trans.transaction_type,
                'posted_at': posted_at,
                'transaction_date': trans_date,
                'location': trans.location,
                'notes': trans.notes,
                'tags': trans.tags,
                'external_transaction_id': trans.external_transaction_id,
                'plaid_transaction_id': trans.plaid_transaction_id,
                'category_source': trans.category_source,
                'ml_confidence': float(trans.ml_confidence) if trans.ml_confidence else None,
                'is_recurring': trans.is_recurring,
                'is_pending': trans.is_pending,
                'is_excluded_from_budget': trans.is_excluded_from_budget,
                'created_at': trans.created_at,
                'updated_at': trans.updated_at,
                'category_name': category_name
            }
            transactions_with_category.append(
                TransactionResponse(**trans_dict))
        except Exception as e:
            logger.error(f"Error serializing transaction {trans.id}: {e}")
            # Skip malformed transactions instead of crashing
            continue

    return TransactionListResponse(
        transactions=transactions_with_category,
        total=total,
        skip=skip,
        limit=limit
    )


@router.get("/stats")
def get_transaction_stats(
    user_id: str = Depends(get_current_user_id),
    start_date: Optional[date] = Query(
        None, description="Start date for stats"),
    end_date: Optional[date] = Query(None, description="End date for stats"),
    db: Session = Depends(get_database)
):
    """Get transaction statistics for authenticated user with month-over-month changes"""

    today = date.today()
    current_month_start = today.replace(day=1)
    prev_month_start = (current_month_start - timedelta(days=1)).replace(day=1)
    prev_month_end = current_month_start - timedelta(days=1)

    # Current month income (all amounts positive, type field distinguishes)
    current_income = db.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "income",
        Transaction.transaction_date >= current_month_start,
        Transaction.transaction_date <= today
    ).scalar() or 0
    current_income = float(current_income)

    # Current month expense
    current_expense = db.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        Transaction.transaction_date >= current_month_start,
        Transaction.transaction_date <= today
    ).scalar() or 0
    current_expense = float(current_expense)

    # Previous month income
    prev_income = db.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "income",
        Transaction.transaction_date >= prev_month_start,
        Transaction.transaction_date <= prev_month_end
    ).scalar() or 0
    prev_income = float(prev_income)

    # Previous month expense
    prev_expense = db.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        Transaction.transaction_date >= prev_month_start,
        Transaction.transaction_date <= prev_month_end
    ).scalar() or 0
    prev_expense = float(prev_expense)

    # Calculate savings rates
    current_savings_rate = ((current_income - current_expense) /
                            current_income * 100) if current_income > 0 else 0
    prev_savings_rate = ((prev_income - prev_expense) /
                         prev_income * 100) if prev_income > 0 else 0

    # Calculate percentage changes
    income_change = ((current_income - prev_income) /
                     prev_income * 100) if prev_income > 0 else 0
    expense_change = ((current_expense - prev_expense) /
                      prev_expense * 100) if prev_expense > 0 else 0
    savings_change = current_savings_rate - \
        prev_savings_rate  # Point difference for savings rate

    # Tet fund progress (check for Tet-related budgets/goals)
    tet_progress = 0
    tet_change = 0
    try:
        from ...models.budget import Budget
        tet_budget = db.query(Budget).filter(
            Budget.user_id == user_id,
            Budget.status == "active",
            Budget.name.ilike("%tết%") | Budget.name.ilike("%tet%")
        ).first()
        if tet_budget and tet_budget.amount and float(tet_budget.amount) > 0:
            # Calculate spent amount for this budget's category in date range
            spent = db.query(func.sum(Transaction.amount)).filter(
                Transaction.user_id == user_id,
                Transaction.category_id == tet_budget.category_id,
                Transaction.transaction_type == "expense",
                Transaction.transaction_date >= tet_budget.start_date,
                Transaction.transaction_date <= tet_budget.end_date
            ).scalar() or 0
            tet_progress = (float(spent) / float(tet_budget.amount)) * 100
    except Exception:
        pass  # If Budget model doesn't exist or query fails, keep defaults

    # Also include legacy stats for backwards compatibility
    query = db.query(Transaction).filter(Transaction.user_id == user_id)
    if start_date:
        query = query.filter(Transaction.transaction_date >= start_date)
    if end_date:
        query = query.filter(Transaction.transaction_date <= end_date)
    transactions = query.all()

    # Legacy stats - use transaction_type for clarity
    income_total = sum(abs(float(tx.amount))
                       for tx in transactions if tx.transaction_type == "income")
    expense_total = sum(abs(float(tx.amount))
                        for tx in transactions if tx.transaction_type == "expense")
    net_cashflow = income_total - expense_total

    total_amount = net_cashflow
    total_count = len(transactions)
    avg_amount = total_amount / total_count if total_count > 0 else 0

    category_stats = {}
    for tx in transactions:
        if tx.category and tx.category.name:
            category_name = tx.category.name
            if category_name not in category_stats:
                category_stats[category_name] = {
                    "count": 0, "amount": 0, "type": tx.transaction_type or "expense"}
            category_stats[category_name]["count"] += 1
            category_stats[category_name]["amount"] += abs(float(tx.amount))

    return {
        # New month-over-month stats
        "monthlyIncome": current_income,
        "monthlyExpense": current_expense,
        "savingsRate": round(current_savings_rate, 1),
        "tetFundProgress": round(tet_progress, 1),
        "incomeChange": round(income_change, 1),
        "expenseChange": round(expense_change, 1),
        "savingsChange": round(savings_change, 1),
        "tetFundChange": round(tet_change, 1),
        # Legacy stats for backwards compatibility
        "total_amount": total_amount,
        "total_count": total_count,
        "average_amount": avg_amount,
        "category_breakdown": category_stats,
        "date_range": {
            "start": start_date,
            "end": end_date
        }
    }


@router.get("/category-spending")
def get_category_spending(
    user_id: str = Depends(get_current_user_id),
    start_date: Optional[date] = Query(
        None, description="Start date for category spending"),
    end_date: Optional[date] = Query(
        None, description="End date for category spending"),
    db: Session = Depends(get_database)
):
    """Get aggregated spending by category for authenticated user"""

    query = db.query(Transaction).filter(Transaction.user_id == user_id)

    if start_date:
        query = query.filter(Transaction.transaction_date >= start_date)

    if end_date:
        query = query.filter(Transaction.transaction_date <= end_date)

    transactions = query.all()

    # Aggregate by category
    category_totals = {}
    total_spending = 0

    for tx in transactions:
        if tx.category and tx.category.name:
            category_name = tx.category.name
            amount = abs(float(tx.amount))

            if category_name not in category_totals:
                category_totals[category_name] = 0

            category_totals[category_name] += amount
            total_spending += amount

    # Format response with percentages
    result = []
    for category, amount in category_totals.items():
        percentage = (amount / total_spending *
                      100) if total_spending > 0 else 0
        result.append({
            "category": category,
            "amount": amount,
            "percentage": round(percentage, 2)
        })

    # Sort by amount descending
    result.sort(key=lambda x: x["amount"], reverse=True)

    return result


@router.get("/insights")
def get_insights(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get AI-generated insights for authenticated user"""

    # Get transactions for the last 30 days
    from datetime import timedelta
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=30)

    query = db.query(Transaction).options(
        joinedload(Transaction.category)
    ).filter(
        Transaction.user_id == user_id,
        Transaction.transaction_date >= start_date,
        Transaction.transaction_date <= end_date
    )

    transactions = query.all()
    insights = []

    if not transactions:
        return insights

    # Calculate basic metrics
    total_spending = sum(abs(float(tx.amount))
                         for tx in transactions if tx.transaction_type == 'expense')
    total_income = sum(abs(float(tx.amount))
                       for tx in transactions if tx.transaction_type == 'income')

    # Insight 1: Spending vs Income
    if total_income > 0:
        spending_ratio = (total_spending / total_income) * 100
        if spending_ratio > 90:
            insights.append({
                "id": "high-spending",
                "type": "warning",
                "title": "Chi tiêu cao",
                "description": f"Bạn đã chi tiêu {spending_ratio:.1f}% thu nhập trong 30 ngày qua. Cân nhắc tiết kiệm thêm."
            })
        elif spending_ratio < 70:
            insights.append({
                "id": "good-savings",
                "type": "success",
                "title": "Tiết kiệm tốt",
                "description": f"Bạn chỉ chi tiêu {spending_ratio:.1f}% thu nhập. Tỷ lệ tiết kiệm rất tốt!"
            })

    # Insight 2: Top spending category
    category_spending = {}
    for tx in transactions:
        if tx.category and tx.transaction_type == 'expense':
            category_name = tx.category.name
            if category_name not in category_spending:
                category_spending[category_name] = 0
            category_spending[category_name] += abs(float(tx.amount))

    if category_spending:
        top_category = max(category_spending.items(), key=lambda x: x[1])
        insights.append({
            "id": "top-category",
            "type": "info",
            "title": f"Danh mục chi tiêu hàng đầu: {top_category[0]}",
            "description": f"Bạn đã chi {top_category[1]:,.0f} VND cho {top_category[0]} trong 30 ngày qua."
        })

    # Insight 3: Transaction frequency
    transaction_count = len(
        [tx for tx in transactions if tx.transaction_type == 'expense'])
    avg_per_day = transaction_count / 30
    if avg_per_day > 3:
        insights.append({
            "id": "high-frequency",
            "type": "info",
            "title": "Giao dịch thường xuyên",
            "description": f"Trung bình {avg_per_day:.1f} giao dịch mỗi ngày. Bạn có thể cân nhắc hợp nhất một số chi tiêu nhỏ."
        })

    return insights


@router.get("/{transaction_id}", response_model=TransactionResponse)
def get_transaction(
    transaction_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get a specific transaction by ID"""

    transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == user_id
    ).first()
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )

    return transaction


@router.put("/{transaction_id}", response_model=TransactionResponse)
def update_transaction(
    transaction_id: uuid.UUID,
    transaction_update: TransactionUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Update a transaction"""

    transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == user_id
    ).first()
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )

    # Validate category exists if provided
    if transaction_update.category_id:
        category = db.query(Category).filter(
            Category.id == transaction_update.category_id).first()
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found"
            )

    # Update fields
    update_data = transaction_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(transaction, field, value)

    # Mark as manually categorized if category was updated
    if transaction_update.category_id is not None:
        transaction.category_source = 'manual'

    db.commit()
    db.refresh(transaction)

    return transaction


@router.delete("/{transaction_id}")
def delete_transaction(
    transaction_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Delete a transaction"""

    transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == user_id
    ).first()
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )

    db.delete(transaction)
    db.commit()

    return {"message": "Transaction deleted successfully"}
