from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.budget import Budget
from ...models.category import Category
from ...models.transaction import Transaction
from ...schemas.budget import (
    Budget as BudgetSchema,
    BudgetCreate,
    BudgetUpdate,
    BudgetWithAnalytics,
    SpendingAnalysis
)

router = APIRouter()


@router.get("/debug")
async def debug_auth_and_db(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Debug endpoint to check authentication and database"""
    return {
        "authenticated_user_id": user_id,
        "user_id_type": str(type(user_id)),
        "category_count": db.query(Category).count(),
        "system_category_count": db.query(Category).filter(Category.is_system_category == True).count(),
        "transportation_category": db.query(Category).filter(
            Category.id == "550e8400-e29b-41d4-a716-446655440002"
        ).first() is not None
    }


def validate_category_access(category_id: uuid.UUID, user_id: str, db: Session) -> Category:
    """
    Validate that a category exists and user has access to it.
    Allows access to both user-specific categories and system categories.
    """
    try:
        # DEBUG: Add logging
        print(
            f"DEBUG: validate_category_access called with category_id={category_id} (type: {type(category_id)}), user_id={user_id}")

        # FIXED: Handle NULL user_id properly for system categories
        # The issue: SQL NULL == "string" evaluates to NULL (falsy), not FALSE
        # Solution: Use proper NULL handling in SQLAlchemy
        from sqlalchemy import and_

        category = db.query(Category).filter(
            Category.id == category_id,
            or_(
                # User's own categories: user_id must match and not be NULL
                and_(Category.user_id.isnot(None),
                     Category.user_id == user_id),
                # System categories: accessible to all users
                Category.is_system_category == True
            )
        ).first()

        print(f"DEBUG: Query result: {category}")

        if not category:
            print(f"DEBUG: Category not found, checking if exists at all...")
            # Check if category exists at all for better error messages
            category_exists = db.query(Category).filter(
                Category.id == category_id).first()
            print(f"DEBUG: Category exists check: {category_exists}")

            if not category_exists:
                print(f"DEBUG: Raising 404 - Category does not exist")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Category with ID {category_id} does not exist"
                )
            else:
                # Category exists but user doesn't have access - FIXED THE BUG
                category_name = category_exists.name if category_exists else "Unknown"
                print(
                    f"DEBUG: Raising 403 - Category exists but no access: {category_name}")
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"You do not have access to category '{category_name}'"
                )

        print(
            f"DEBUG: Validation successful, returning category: {category.name}")
        return category
    except HTTPException:
        raise
    except ValueError as e:
        print(f"DEBUG: ValueError caught: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid category ID format"
        )
    except Exception as e:
        print(f"DEBUG: Unexpected error in validate_category_access: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error: {str(e)}"
        )


def get_budget_query_with_category_validation(user_id: str, db: Session):
    """
    Get base budget query with proper category validation.
    Ensures user can only access budgets with categories they have access to.
    """
    # FIXED: Handle NULL user_id properly for system categories
    return db.query(Budget).join(Category).filter(
        Budget.user_id == user_id,
        or_(
            # User's own categories: user_id must match and not be NULL
            and_(Category.user_id.isnot(None), Category.user_id == user_id),
            # System categories: accessible to all users
            Category.is_system_category == True
        )
    )


def calculate_budget_analytics(budget: Budget, db: Session) -> BudgetWithAnalytics:
    """Calculate budget analytics with spending data"""
    from sqlalchemy import func

    # Get category name separately to avoid relationship issues
    category = db.query(Category).filter(
        Category.id == budget.category_id).first()
    category_name = category.name if category else "Unknown"

    # Calculate actual spent amount from transactions (not mock data)
    spent = Decimal("0")
    if budget.category_id:
        # Use a unified date expression with proper fallbacks:
        # 1) transaction_date
        # 2) date(posted_at)
        # 3) date(created_at)
        date_expr = func.coalesce(
            Transaction.transaction_date,
            func.date(Transaction.posted_at),
            func.date(Transaction.created_at),
        )

        spent_result = (
            db.query(func.coalesce(func.sum(Transaction.amount), Decimal("0")))
            .filter(
                Transaction.category_id == budget.category_id,
                Transaction.user_id == budget.user_id,
                Transaction.transaction_type == "expense",
                date_expr >= budget.start_date,
                date_expr <= budget.end_date,
            )
            .scalar()
        )
        spent = Decimal(str(spent_result)) if spent_result else Decimal("0")

    remaining = budget.amount - spent
    percentage_used = float(spent / budget.amount) if budget.amount > 0 else 0

    # Calculate days remaining
    if budget.end_date:
        days_remaining = (budget.end_date - datetime.now().date()).days
    else:
        # Default period calculation
        period_value = budget.period_type.value if hasattr(
            budget.period_type, 'value') else budget.period_type
        if period_value == "weekly":
            days_remaining = 7
        elif period_value == "monthly":
            days_remaining = 30
        else:  # yearly
            days_remaining = 365

    is_over_budget = spent > budget.amount
    projected_overage = None
    if percentage_used > 0.8:  # 80% threshold
        projected_overage = float(spent * Decimal("1.2") - budget.amount)

    return BudgetWithAnalytics(
        id=budget.id,
        category_id=budget.category_id,
        category_name=category_name,
        amount=budget.amount,
        period_type=budget.period_type,
        start_date=budget.start_date,
        end_date=budget.end_date,
        is_active=budget.status == 'active',  # Convert status to is_active
        alert_threshold=budget.alert_threshold,
        created_at=budget.created_at,
        updated_at=budget.updated_at,
        spent=spent,
        remaining=remaining,
        percentage_used=percentage_used,
        days_remaining=days_remaining,
        is_over_budget=is_over_budget,
        projected_overage=projected_overage
    )


@router.get("/", response_model=List[BudgetWithAnalytics])
async def get_budgets(
    active_only: bool = True,
    category_id: Optional[uuid.UUID] = None,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get user budgets"""
    query = get_budget_query_with_category_validation(user_id, db).options(
        joinedload(Budget.category)
    )

    if active_only:
        query = query.filter(Budget.status == 'active')

    if category_id:
        validate_category_access(category_id, user_id, db)
        query = query.filter(Budget.category_id == category_id)

    budgets = query.all()

    # Return budgets with analytics (including spent/remaining/percentage_used)
    return [calculate_budget_analytics(budget, db) for budget in budgets]


@router.post("/", response_model=BudgetSchema, status_code=status.HTTP_201_CREATED)
async def create_budget(
    budget: BudgetCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create new budget"""
    # DEBUG: Log authentication and request details
    print(f"DEBUG: create_budget called")
    print(f"DEBUG: user_id from auth: {user_id} (type: {type(user_id)})")
    print(
        f"DEBUG: budget.category_id: {budget.category_id} (type: {type(budget.category_id)})")

    # Validate category access (allows both user categories and system categories)
    category = validate_category_access(budget.category_id, user_id, db)

    # Check for overlapping active budget for this category and user.
    # Old behavior blocked *any* second budget forever per category, which is wrong for monthly budgets.
    # New behavior only blocks if the date ranges overlap.
    existing = db.query(Budget).filter(
        Budget.category_id == budget.category_id,
        Budget.user_id == user_id,
        Budget.status == 'active',
        # Overlap condition: NOT (existing ends before new starts OR existing starts after new ends)
        ~or_(
            Budget.end_date < budget.start_date,
            Budget.start_date > budget.end_date,
        )
    ).first()

    if existing:
        # Return structured error with existing budget info for better UX
        from ...schemas.budget import Budget as BudgetSchema
        existing_schema = BudgetSchema.model_validate(existing)

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "budget_overlap",
                "message": (
                    f"Active budget already exists for category '{category.name}' "
                    f"in the selected period ({budget.start_date} → {budget.end_date})."
                ),
                "existing_budget": {
                    "id": str(existing.id),
                    "name": existing.name,
                    "category_id": str(existing.category_id),
                    "category_name": category.name,
                    "amount": float(existing.amount),
                    "start_date": str(existing.start_date),
                    "end_date": str(existing.end_date),
                    "period_type": existing.period_type,
                },
                "suggestion": (
                    f"Update existing budget or choose a different period. "
                    f"Existing budget period: {existing.start_date} → {existing.end_date}"
                )
            }
        )

    # Create budget
    db_budget = Budget(
        user_id=user_id,  # Use authenticated user ID from JWT
        category_id=budget.category_id,
        name=budget.name or f"Budget for {category.name}",
        amount=budget.amount,
        period_type=budget.period_type,
        start_date=budget.start_date,
        end_date=budget.end_date,
        alert_threshold=budget.alert_threshold,
        is_hard_limit=budget.is_hard_limit,
        status=budget.status,
        description=budget.description
    )

    db.add(db_budget)
    db.commit()
    db.refresh(db_budget)

    # Return with category name
    return BudgetSchema(
        id=db_budget.id,
        name=db_budget.name,
        category_id=db_budget.category_id,
        category_name=category.name,
        amount=db_budget.amount,
        period_type=db_budget.period_type,
        start_date=db_budget.start_date,
        end_date=db_budget.end_date,
        alert_threshold=db_budget.alert_threshold,
        is_hard_limit=db_budget.is_hard_limit,
        status=db_budget.status,
        description=db_budget.description,
        created_at=db_budget.created_at,
        updated_at=db_budget.updated_at
    )


@router.get("/{budget_id}", response_model=BudgetWithAnalytics)
async def get_budget(
    budget_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get budget by ID with analytics"""
    budget = get_budget_query_with_category_validation(user_id, db).filter(
        Budget.id == budget_id
    ).first()

    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )

    return calculate_budget_analytics(budget, db)


@router.patch("/{budget_id}", response_model=BudgetSchema)
async def update_budget(
    budget_id: uuid.UUID,
    budget_update: BudgetUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Update budget"""
    budget = get_budget_query_with_category_validation(user_id, db).filter(
        Budget.id == budget_id
    ).first()

    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )

    # If updating category_id, validate the new category
    if hasattr(budget_update, 'category_id') and budget_update.category_id:
        validate_category_access(budget_update.category_id, user_id, db)

    # Update fields
    update_data = budget_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(budget, field, value)

    db.commit()
    db.refresh(budget)

    # Return with category name
    budget_dict = budget.__dict__.copy()
    # Get category name separately
    category = db.query(Category).filter(
        Category.id == budget.category_id).first()
    budget_dict['category_name'] = category.name if category else "Unknown"

    return BudgetSchema(**budget_dict)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_budget(
    budget_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Delete budget"""
    budget = get_budget_query_with_category_validation(user_id, db).filter(
        Budget.id == budget_id
    ).first()

    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )

    db.delete(budget)
    db.commit()

    return None


@router.get("/{budget_id}/spending", response_model=SpendingAnalysis)
async def get_spending_analysis(
    budget_id: uuid.UUID,
    period: str = "current",
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get spending analysis for budget"""
    budget = get_budget_query_with_category_validation(user_id, db).filter(
        Budget.id == budget_id
    ).first()

    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found"
        )

    # Mock spending analysis data
    return SpendingAnalysis(
        budget_id=str(budget.id),
        period=period,
        total_spent=Decimal("275.50"),
        average_transaction=Decimal("25.00"),
        transaction_count=11,
        top_merchants=[
            {"merchant_name": "Starbucks", "amount": Decimal(
                "45.00"), "transaction_count": 3},
            {"merchant_name": "McDonald's", "amount": Decimal(
                "32.50"), "transaction_count": 2},
            {"merchant_name": "Grocery Store", "amount": Decimal(
                "120.00"), "transaction_count": 4}
        ],
        daily_spending=[
            {"date": "2025-09-25", "amount": Decimal("15.00")},
            {"date": "2025-09-26", "amount": Decimal("25.50")},
            {"date": "2025-09-27", "amount": Decimal("45.00")},
            {"date": "2025-09-28", "amount": Decimal("30.00")},
            {"date": "2025-09-29", "amount": Decimal("20.00")},
            {"date": "2025-09-30", "amount": Decimal("35.00")}
        ]
    )
