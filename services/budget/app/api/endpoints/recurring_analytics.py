"""
Recurring transaction analytics endpoints:
- Next 12 occurrences
- Calendar view
- Upcoming events check
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from typing import List, Optional, Dict, Any
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from decimal import Decimal
import uuid

from ...core.database import get_database
from ...core.auth import get_current_user_id
from ...models.recurring_transaction import RecurringTransaction, RecurrenceType
from ...models.goal import Goal
from pydantic import BaseModel

router = APIRouter()


class OccurrenceDate(BaseModel):
    date: str
    amount: Decimal
    description: str
    recurring_id: uuid.UUID
    is_past: bool


class CalendarEvent(BaseModel):
    date: str
    events: List[Dict[str, Any]]  # Recurring + Goals


class UpcomingEvent(BaseModel):
    date: str
    type: str  # "recurring" or "goal"
    description: str
    amount: Decimal
    entity_id: uuid.UUID
    days_until: int


def calculate_next_occurrences(
    recurring: RecurringTransaction,
    count: int = 12,
    start_from: Optional[date] = None
) -> List[date]:
    """Calculate next N occurrence dates for a recurring transaction"""
    if start_from is None:
        start_from = max(recurring.next_occurrence, date.today())

    occurrences = []
    current = start_from

    # If recurring has end_date, respect it
    end_date = recurring.end_date

    for _ in range(count):
        if end_date and current > end_date:
            break

        occurrences.append(current)

        # Calculate next occurrence
        if recurring.recurrence_type == RecurrenceType.daily:
            current += timedelta(days=1)
        elif recurring.recurrence_type == RecurrenceType.weekly:
            current += timedelta(weeks=1)
        elif recurring.recurrence_type == RecurrenceType.monthly:
            current = current + relativedelta(months=1)
        elif recurring.recurrence_type == RecurrenceType.yearly:
            current = current + relativedelta(years=1)
        else:
            break

    return occurrences


@router.get("/{recurring_id}/next-occurrences", response_model=List[OccurrenceDate])
async def get_next_occurrences(
    recurring_id: uuid.UUID,
    count: int = Query(12, ge=1, le=24),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Get next N occurrence dates for a recurring transaction.
    Useful for users to see upcoming payments/income and prepare.
    """
    recurring = db.query(RecurringTransaction).filter(
        RecurringTransaction.id == recurring_id,
        RecurringTransaction.user_id == user_id
    ).first()

    if not recurring:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurring transaction not found"
        )

    occurrences = calculate_next_occurrences(recurring, count)
    today = date.today()

    result = []
    for occ_date in occurrences:
        result.append(OccurrenceDate(
            date=occ_date.isoformat(),
            amount=Decimal(str(recurring.amount)),
            description=recurring.description,
            recurring_id=recurring_id,
            is_past=occ_date < today
        ))

    return result


@router.get("/calendar", response_model=List[CalendarEvent])
async def get_calendar_view(
    start_date: date = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: date = Query(..., description="End date (YYYY-MM-DD)"),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Get calendar view of recurring transactions and goal deadlines.
    Returns events grouped by date.
    """
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date must be after start_date"
        )

    # Get active recurring transactions
    recurring_list = db.query(RecurringTransaction).filter(
        RecurringTransaction.user_id == user_id,
        RecurringTransaction.is_active == True,
        or_(
            RecurringTransaction.end_date.is_(None),
            RecurringTransaction.end_date >= start_date
        )
    ).all()

    # Get active goals with deadlines
    goals = db.query(Goal).filter(
        Goal.user_id == user_id,
        Goal.achieved == False,
        Goal.target_date.isnot(None),
        Goal.target_date >= start_date,
        Goal.target_date <= end_date
    ).all()

    # Build calendar events
    events_by_date: Dict[str, List[Dict[str, Any]]] = {}

    # Process recurring transactions
    for recurring in recurring_list:
        occurrences = calculate_next_occurrences(
            recurring,
            count=100,  # Enough for calendar range
            start_from=start_date
        )

        for occ_date in occurrences:
            if start_date <= occ_date <= end_date:
                date_str = occ_date.isoformat()
                if date_str not in events_by_date:
                    events_by_date[date_str] = []

                events_by_date[date_str].append({
                    "type": "recurring",
                    "id": str(recurring.id),
                    "description": recurring.description,
                    "amount": float(recurring.amount),
                    "transaction_type": recurring.transaction_type,
                    "recurrence_type": recurring.recurrence_type.value
                })

    # Process goals
    for goal in goals:
        if goal.target_date:
            date_str = goal.target_date.isoformat()
            if date_str not in events_by_date:
                events_by_date[date_str] = []

            events_by_date[date_str].append({
                "type": "goal",
                "id": str(goal.id),
                "name": goal.name,
                "target_amount": float(goal.target_amount),
                "current_amount": float(goal.current_amount),
                "progress_percent": float((goal.current_amount / goal.target_amount * 100) if goal.target_amount > 0 else 0)
            })

    # Convert to response format
    result = []
    for date_str in sorted(events_by_date.keys()):
        result.append(CalendarEvent(
            date=date_str,
            events=events_by_date[date_str]
        ))

    return result


@router.get("/upcoming-events", response_model=List[UpcomingEvent])
async def get_upcoming_events(
    days: int = Query(30, ge=1, le=365,
                      description="Number of days to look ahead"),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_database)
):
    """
    Get upcoming financial events (recurring transactions + goal deadlines).
    Helps users prepare for upcoming expenses/income.
    """
    today = date.today()
    end_date = today + timedelta(days=days)

    upcoming = []

    # Get active recurring transactions
    recurring_list = db.query(RecurringTransaction).filter(
        RecurringTransaction.user_id == user_id,
        RecurringTransaction.is_active == True,
        RecurringTransaction.next_occurrence <= end_date,
        or_(
            RecurringTransaction.end_date.is_(None),
            RecurringTransaction.end_date >= today
        )
    ).all()

    for recurring in recurring_list:
        # Get all occurrences in range
        occurrences = calculate_next_occurrences(
            recurring,
            count=100,
            start_from=max(recurring.next_occurrence, today)
        )

        for occ_date in occurrences:
            if today <= occ_date <= end_date:
                days_until = (occ_date - today).days
                upcoming.append(UpcomingEvent(
                    date=occ_date.isoformat(),
                    type="recurring",
                    description=recurring.description,
                    amount=Decimal(str(recurring.amount)),
                    entity_id=recurring.id,
                    days_until=days_until
                ))

    # Get active goals with deadlines
    goals = db.query(Goal).filter(
        Goal.user_id == user_id,
        Goal.achieved == False,
        Goal.target_date.isnot(None),
        Goal.target_date >= today,
        Goal.target_date <= end_date
    ).all()

    for goal in goals:
        if goal.target_date:
            days_until = (goal.target_date - today).days
            upcoming.append(UpcomingEvent(
                date=goal.target_date.isoformat(),
                type="goal",
                description=f"Goal deadline: {goal.name}",
                amount=Decimal(str(goal.target_amount)),
                entity_id=goal.id,
                days_until=days_until
            ))

    # Sort by date
    upcoming.sort(key=lambda x: x.date)

    return upcoming
