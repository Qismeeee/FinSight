"""
Scheduler for recurring transactions processing.
Uses APScheduler for cron-like job scheduling.
"""

import logging
from datetime import date, datetime
from typing import Optional
from contextlib import contextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.recurring_transaction import RecurringTransaction, RecurrenceType
from app.models.transaction import Transaction
from dateutil.relativedelta import relativedelta
from datetime import timedelta

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler: Optional[AsyncIOScheduler] = None


@contextmanager
def get_db_session():
    """Context manager for database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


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


async def process_recurring_transactions():
    """
    Process all due recurring transactions.
    This function is called by the scheduler every day at midnight.
    """
    logger.info("🔄 Starting recurring transactions processing...")
    start_time = datetime.now()
    
    with get_db_session() as db:
        today = date.today()
        
        # Get all active recurring transactions that are due
        due_recurring = db.query(RecurringTransaction).filter(
            RecurringTransaction.is_active == True,
            RecurringTransaction.next_occurrence <= today
        ).all()
        
        generated_count = 0
        error_count = 0
        
        for recurring in due_recurring:
            try:
                # Check if end_date has passed
                if recurring.end_date and recurring.next_occurrence > recurring.end_date:
                    recurring.is_active = False
                    logger.info(f"  ⏹️ Deactivated (expired): {recurring.description}")
                    continue
                
                # Generate transaction
                # Normalize amount based on transaction_type to match API convention:
                # - expense: POSITIVE amount
                # - income: NEGATIVE amount
                raw_amount = float(recurring.amount or 0)
                if recurring.transaction_type == "expense":
                    amount = abs(raw_amount)
                elif recurring.transaction_type == "income":
                    amount = -abs(raw_amount)
                else:
                    amount = raw_amount
                
                new_transaction = Transaction(
                    user_id=recurring.user_id,
                    description=f"{recurring.description}",
                    amount=amount,
                    transaction_type=recurring.transaction_type,
                    category_id=recurring.category_id,
                    transaction_date=recurring.next_occurrence,
                    posted_at=recurring.next_occurrence,
                    is_recurring=True,
                    category_source='recurring',
                    notes=f"Tự động từ giao dịch định kỳ"
                )
                
                db.add(new_transaction)
                
                # Update recurring transaction
                recurring.last_generated = recurring.next_occurrence
                recurring.next_occurrence = calculate_next_occurrence(
                    recurring.next_occurrence, recurring.recurrence_type
                )
                
                # Check if next occurrence is past end_date
                if recurring.end_date and recurring.next_occurrence > recurring.end_date:
                    recurring.is_active = False
                
                recurring.updated_at = today
                generated_count += 1
                
                logger.info(f"  ✅ Generated: {recurring.description} - {recurring.amount:,.0f} VNĐ")
                
            except Exception as e:
                error_count += 1
                logger.error(f"  ❌ Error processing {recurring.description}: {e}")
        
        # Commit all changes
        db.commit()
        
        duration = (datetime.now() - start_time).total_seconds()
        logger.info(f"🔄 Recurring processing complete: {generated_count} generated, {error_count} errors in {duration:.2f}s")
        
        return {
            "generated": generated_count,
            "errors": error_count,
            "duration": duration
        }


async def check_budget_alerts():
    """
    Check budget usage and create notifications for approaching limits.
    Delegates threshold logic to the AlertEngine so nothing is hardcoded.
    """
    logger.info("📊 Checking budget alerts...")

    with get_db_session() as db:
        from sqlalchemy import func
        from app.models.budget import Budget
        from app.services.alert_engine import AlertEngine, BudgetUsageContext

        today = date.today()

        # Get active budgets
        active_budgets = db.query(Budget).filter(
            Budget.start_date <= today,
            Budget.end_date >= today,
            Budget.status == 'active'
        ).all()

        engine = AlertEngine(db)
        alerts_created = 0

        for budget in active_budgets:
            # Calculate spent amount for this budget period
            spent = db.query(func.sum(Transaction.amount)).filter(
                Transaction.user_id == budget.user_id,
                Transaction.category_id == budget.category_id,
                Transaction.transaction_type == 'expense',
                Transaction.transaction_date >= budget.start_date,
                Transaction.transaction_date <= budget.end_date
            ).scalar() or 0

            ctx = BudgetUsageContext(
                user_id=budget.user_id,
                budget_id=budget.id,
                category_id=budget.category_id,
                budget_amount=budget.amount,
                spent_amount=spent,
                period_start=budget.start_date,
                period_end=budget.end_date,
            )

            alerts_created += engine.evaluate_budget_usage(ctx)

        db.commit()
        logger.info(f"📊 Budget alerts check complete: {alerts_created} alerts created")


async def check_goal_progress():
    """
    Check goal progress and celebrate achievements.
    Delegates notification emission to the AlertEngine.
    """
    logger.info("🎯 Checking goal progress...")

    with get_db_session() as db:
        from app.models.goal import Goal
        from app.services.alert_engine import AlertEngine

        engine = AlertEngine(db)

        # Find goals that are newly achieved
        goals = db.query(Goal).filter(
            Goal.achieved == False,
            Goal.current_amount >= Goal.target_amount
        ).all()

        for goal in goals:
            goal.achieved = True
            engine.emit_goal_completed(
                user_id=goal.user_id,
                goal_id=goal.id,
                goal_name=goal.name,
                target_amount=goal.target_amount,
            )
            logger.info(f"  🎉 Goal achieved: {goal.name}")

        db.commit()


def init_scheduler():
    """Initialize and start the scheduler."""
    global scheduler
    
    if scheduler is not None:
        logger.warning("Scheduler already initialized")
        return scheduler
    
    scheduler = AsyncIOScheduler(timezone="Asia/Ho_Chi_Minh")
    
    # Process recurring transactions every day at 00:05
    scheduler.add_job(
        process_recurring_transactions,
        CronTrigger(hour=0, minute=5),
        id="process_recurring",
        name="Process Recurring Transactions",
        replace_existing=True
    )
    
    # Check budget alerts every day at 08:00
    scheduler.add_job(
        check_budget_alerts,
        CronTrigger(hour=8, minute=0),
        id="check_budgets",
        name="Check Budget Alerts",
        replace_existing=True
    )
    
    # Check goal progress every day at 20:00
    scheduler.add_job(
        check_goal_progress,
        CronTrigger(hour=20, minute=0),
        id="check_goals",
        name="Check Goal Progress",
        replace_existing=True
    )
    
    scheduler.start()
    logger.info("✅ Scheduler started with jobs:")
    for job in scheduler.get_jobs():
        logger.info(f"   - {job.name}: {job.trigger}")
    
    return scheduler


def shutdown_scheduler():
    """Shutdown the scheduler."""
    global scheduler
    
    if scheduler is not None:
        scheduler.shutdown()
        scheduler = None
        logger.info("✅ Scheduler shutdown complete")


def get_scheduler() -> Optional[AsyncIOScheduler]:
    """Get the scheduler instance."""
    return scheduler


async def run_job_now(job_id: str):
    """Manually trigger a job to run immediately."""
    if scheduler is None:
        raise RuntimeError("Scheduler not initialized")
    
    job = scheduler.get_job(job_id)
    if job is None:
        raise ValueError(f"Job not found: {job_id}")
    
    # Run the job function directly
    if job_id == "process_recurring":
        return await process_recurring_transactions()
    elif job_id == "check_budgets":
        return await check_budget_alerts()
    elif job_id == "check_goals":
        return await check_goal_progress()
    else:
        raise ValueError(f"Unknown job: {job_id}")
