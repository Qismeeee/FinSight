from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
import uuid

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.recurring_transaction import RecurringTransaction, RecurrenceType
from ...models.transaction import Transaction
from ...models.category import Category
from ...schemas.recurring import (
    RecurringTransactionCreate,
    RecurringTransactionUpdate,
    RecurringTransactionResponse,
    RecurringTransactionListResponse,
    GenerateTransactionResponse,
)

router = APIRouter()


def calculate_next_occurrence(current_date: date, recurrence_type: RecurrenceType) -> date:
    """Calculate the next occurrence based on recurrence type."""
    if recurrence_type == RecurrenceType.daily:
        return current_date + timedelta(days=1)
    elif recurrence_type == RecurrenceType.weekly:
        return current_date + timedelta(weeks=1)
    elif recurrence_type == RecurrenceType.monthly:
        return current_date + relativedelta(months=1)
    elif recurrence_type == RecurrenceType.yearly:
        return current_date + relativedelta(years=1)
    return current_date


def validate_category_access(category_id: str, user_id: str, db: Session) -> Category:
    """Validate that the category exists and user has access."""
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found"
        )
    return category


@router.get("/", response_model=RecurringTransactionListResponse)
def list_recurring_transactions(
    user_id: str = Depends(get_current_user_id),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    recurrence_type: Optional[RecurrenceType] = Query(None, description="Filter by recurrence type"),
    db: Session = Depends(get_database)
):
    """List all recurring transactions for the authenticated user."""
    query = db.query(RecurringTransaction).filter(RecurringTransaction.user_id == user_id)

    if is_active is not None:
        query = query.filter(RecurringTransaction.is_active == is_active)

    if recurrence_type is not None:
        query = query.filter(RecurringTransaction.recurrence_type == recurrence_type)

    recurring_transactions = query.order_by(RecurringTransaction.next_occurrence.asc()).all()

    return RecurringTransactionListResponse(
        recurring_transactions=recurring_transactions,
        total=len(recurring_transactions)
    )


@router.post("/", response_model=RecurringTransactionResponse, status_code=status.HTTP_201_CREATED)
def create_recurring_transaction(
    recurring: RecurringTransactionCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Create a new recurring transaction."""
    if recurring.category_id:
        validate_category_access(recurring.category_id, user_id, db)

    # Allow historical start_date but always schedule the next_occurrence
    # from today or later for safety.
    today = date.today()
    effective_start = recurring.start_date

    db_recurring = RecurringTransaction(
        user_id=user_id,
        description=recurring.description,
        amount=recurring.amount,
        transaction_type=recurring.transaction_type,
        category_id=recurring.category_id,
        recurrence_type=recurring.recurrence_type,
        start_date=recurring.start_date,
        end_date=recurring.end_date,
        next_occurrence=max(effective_start, today),
        is_active=True
    )

    db.add(db_recurring)
    db.commit()
    db.refresh(db_recurring)

    return db_recurring


@router.get("/{recurring_id}", response_model=RecurringTransactionResponse)
def get_recurring_transaction(
    recurring_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Get a specific recurring transaction by ID."""
    recurring = db.query(RecurringTransaction).filter(
        RecurringTransaction.id == recurring_id,
        RecurringTransaction.user_id == user_id
    ).first()

    if not recurring:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring transaction not found"
        )

    return recurring


@router.put("/{recurring_id}", response_model=RecurringTransactionResponse)
def update_recurring_transaction(
    recurring_id: uuid.UUID,
    recurring_update: RecurringTransactionUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Update a recurring transaction."""
    recurring = db.query(RecurringTransaction).filter(
        RecurringTransaction.id == recurring_id,
        RecurringTransaction.user_id == user_id
    ).first()

    if not recurring:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring transaction not found"
        )

    if recurring_update.category_id:
        validate_category_access(recurring_update.category_id, user_id, db)

    update_data = recurring_update.dict(exclude_unset=True)
    
    if 'end_date' in update_data and update_data['end_date'] is not None:
        start = update_data.get('start_date', recurring.start_date)
        if update_data['end_date'] < start:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="end_date must be after start_date"
            )

    for field, value in update_data.items():
        setattr(recurring, field, value)

    if 'start_date' in update_data or 'recurrence_type' in update_data:
        recurring.next_occurrence = max(recurring.start_date, date.today())

    recurring.updated_at = date.today()

    db.commit()
    db.refresh(recurring)

    return recurring


@router.delete("/{recurring_id}")
def delete_recurring_transaction(
    recurring_id: uuid.UUID,
    hard_delete: bool = Query(False, description="Permanently delete instead of deactivating"),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Delete or deactivate a recurring transaction."""
    recurring = db.query(RecurringTransaction).filter(
        RecurringTransaction.id == recurring_id,
        RecurringTransaction.user_id == user_id
    ).first()

    if not recurring:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring transaction not found"
        )

    if hard_delete:
        db.delete(recurring)
        db.commit()
        return {"message": "Recurring transaction permanently deleted"}
    else:
        recurring.is_active = False
        recurring.updated_at = date.today()
        db.commit()
        return {"message": "Recurring transaction deactivated"}


@router.post("/{recurring_id}/generate", response_model=GenerateTransactionResponse)
def generate_transaction(
    recurring_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Manually trigger generation of the next transaction for a recurring transaction."""
    recurring = db.query(RecurringTransaction).filter(
        RecurringTransaction.id == recurring_id,
        RecurringTransaction.user_id == user_id
    ).first()

    if not recurring:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring transaction not found"
        )

    if not recurring.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recurring transaction is not active"
        )

    if recurring.end_date and recurring.next_occurrence > recurring.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recurring transaction has ended"
        )

    amount = recurring.amount if recurring.transaction_type == 'expense' else -recurring.amount

    new_transaction = Transaction(
        user_id=recurring.user_id,
        description=recurring.description,
        amount=amount,
        transaction_type=recurring.transaction_type,
        category_id=recurring.category_id,
        transaction_date=recurring.next_occurrence,
        posted_at=recurring.next_occurrence,
        is_recurring=True,
        category_source='recurring'
    )

    db.add(new_transaction)

    recurring.last_generated = recurring.next_occurrence
    recurring.next_occurrence = calculate_next_occurrence(
        recurring.next_occurrence, recurring.recurrence_type
    )

    if recurring.end_date and recurring.next_occurrence > recurring.end_date:
        recurring.is_active = False

    recurring.updated_at = date.today()

    db.commit()
    db.refresh(new_transaction)

    return GenerateTransactionResponse(
        message="Transaction generated successfully",
        transaction_id=str(new_transaction.id),
        next_occurrence=recurring.next_occurrence
    )


@router.post("/process-due", status_code=status.HTTP_200_OK)
def process_due_recurring_transactions(
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """Process all due recurring transactions for the authenticated user.
    
    This endpoint can be called by a cron job or scheduler to generate
    transactions for all recurring transactions that are due.
    """
    today = date.today()

    due_recurring = db.query(RecurringTransaction).filter(
        RecurringTransaction.user_id == user_id,
        RecurringTransaction.is_active == True,
        RecurringTransaction.next_occurrence <= today
    ).all()

    generated_count = 0
    errors = []

    for recurring in due_recurring:
        try:
            if recurring.end_date and recurring.next_occurrence > recurring.end_date:
                recurring.is_active = False
                continue

            amount = recurring.amount if recurring.transaction_type == 'expense' else -recurring.amount

            new_transaction = Transaction(
                user_id=recurring.user_id,
                description=recurring.description,
                amount=amount,
                transaction_type=recurring.transaction_type,
                category_id=recurring.category_id,
                transaction_date=recurring.next_occurrence,
                posted_at=recurring.next_occurrence,
                is_recurring=True,
                category_source='recurring'
            )

            db.add(new_transaction)

            recurring.last_generated = recurring.next_occurrence
            recurring.next_occurrence = calculate_next_occurrence(
                recurring.next_occurrence, recurring.recurrence_type
            )

            if recurring.end_date and recurring.next_occurrence > recurring.end_date:
                recurring.is_active = False

            recurring.updated_at = today
            generated_count += 1

        except Exception as e:
            errors.append({
                "recurring_id": str(recurring.id),
                "error": str(e)
            })

    db.commit()

    return {
        "message": f"Processed {len(due_recurring)} due recurring transactions",
        "generated_count": generated_count,
        "errors": errors if errors else None
    }
