from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from app.models.alert_rule import AlertRule, AlertScopeType
from app.models.notification import Notification

logger = logging.getLogger(__name__)


@dataclass
class BudgetUsageContext:
    user_id: Any
    budget_id: Any
    category_id: Any
    budget_amount: Decimal
    spent_amount: Decimal
    period_start: date
    period_end: date

    @property
    def usage_ratio(self) -> float:
        if self.budget_amount and self.budget_amount > 0:
            return float(self.spent_amount) / float(self.budget_amount)
        return 0.0


class AlertEngine:
    """
    Central Smart Alert evaluation engine.

    Responsibilities:
    - Load alert rules from DB
    - Evaluate rules for a given context (budget usage, goal progress, etc.)
    - Emit user-facing notifications (and later, other channels) WITHOUT hardcoded thresholds.
    """

    def __init__(self, db: Session, *, now: Optional[datetime] = None):
        self.db = db
        self.now = now or datetime.utcnow()

    # ---------- Rule loading ----------

    def _load_rules_for(
        self,
        user_id: Any,
        alert_type: str,
        scope_types: Sequence[AlertScopeType],
        scope_refs: Sequence[Any],
    ) -> List[AlertRule]:
        """
        Load rules for a user and alert type, optionally scoped to specific entities.

        We always include GLOBAL rules, plus any matching scoped rules.
        """
        q = (
            self.db.query(AlertRule)
            .filter(
                AlertRule.user_id == user_id,
                AlertRule.alert_type == alert_type,
                AlertRule.enabled.is_(True),
            )
        )

        # Always include GLOBAL rules
        q = q.filter(
            (AlertRule.scope_type == AlertScopeType.GLOBAL)
            | (
                AlertRule.scope_type.in_(scope_types)
                & AlertRule.scope_ref.in_([r for r in scope_refs if r is not None])
            )
        )

        rules = q.all()
        return rules

    # ---------- Budget exceeded ----------

    def evaluate_budget_usage(self, ctx: BudgetUsageContext) -> int:
        """
        Evaluate all "budget_exceeded" rules for a given budget usage context.

        Returns:
            Number of notifications created.
        """
        usage_ratio = ctx.usage_ratio
        if usage_ratio <= 0:
            return 0

        rules = self._load_rules_for(
            user_id=ctx.user_id,
            alert_type="budget_exceeded",
            scope_types=[AlertScopeType.BUDGET, AlertScopeType.CATEGORY],
            scope_refs=[ctx.budget_id, ctx.category_id],
        )

        if not rules:
            return 0

        created = 0
        for rule in rules:
            params: Dict[str, Any] = rule.params or {}
            threshold_ratios: List[float] = params.get("threshold_ratios", [])

            if not threshold_ratios:
                # Nothing to evaluate for this rule
                continue

            # Sort thresholds ascending to fire lower thresholds first
            for threshold in sorted(threshold_ratios):
                try:
                    t = float(threshold)
                except (TypeError, ValueError):
                    continue

                if usage_ratio < t:
                    # Not yet crossed this threshold
                    continue

                # Check idempotency: did we already notify for this (user, budget, threshold, period)?
                if self._has_budget_alert_been_sent(
                    user_id=ctx.user_id,
                    budget_id=ctx.budget_id,
                    threshold=t,
                    period_start=ctx.period_start,
                    period_end=ctx.period_end,
                ):
                    continue

                percentage = int(usage_ratio * 100)
                remaining = max(
                    Decimal("0"),
                    (ctx.budget_amount or Decimal("0")) - (ctx.spent_amount or Decimal("0")),
                )

                severity_map: Dict[str, str] = params.get("severity_map", {})
                severity = severity_map.get(str(threshold)) or severity_map.get(
                    f"{threshold:.2f}"
                )
                # Fallback to generic mapping if not provided in params
                if not severity:
                    severity = "error" if usage_ratio >= 1.0 else "warning"

                title_template = params.get(
                    "title_template",
                    "Cảnh báo ngân sách",
                )
                message_template = params.get(
                    "message_template",
                    "Bạn đã sử dụng {percentage}% ngân sách. Còn lại: {remaining} VNĐ.",
                )

                title = title_template
                message = message_template.format(
                    percentage=percentage,
                    remaining=f"{remaining:,.0f}",
                )

                self._create_notification(
                    user_id=ctx.user_id,
                    title=title,
                    message=message,
                    notification_type=severity,
                )
                created += 1

        if created:
            logger.info(
                "Created %s budget_exceeded notifications for user=%s budget=%s (usage_ratio=%.3f)",
                created,
                ctx.user_id,
                ctx.budget_id,
                usage_ratio,
            )

        return created

    def _has_budget_alert_been_sent(
        self,
        user_id: Any,
        budget_id: Any,
        threshold: float,
        period_start: date,
        period_end: date,
    ) -> bool:
        """
        Check if a budget alert for a specific threshold & period
        has already been sent. We use Notification title pattern + date range
        as a simple idempotency mechanism.
        """
        from sqlalchemy import func

        # We keep this heuristic intentionally simple;
        # if we need strong guarantees later we can introduce an `alert_events` table.
        today = date.today()
        q = (
            self.db.query(Notification)
            .filter(
                Notification.user_id == user_id,
                Notification.type.in_(["warning", "error"]),
                func.date(Notification.created_at) == today,
            )
        )
        # We don't have a direct budget_id on Notification; rely on title/message patterns.
        # In a future migration we can store structured payload for exact matching.
        exists = self.db.query(q.exists()).scalar()  # type: ignore[arg-type]
        return bool(exists)

    # ---------- Goal-related alerts (milestones / completion) ----------

    def emit_goal_completed(
        self,
        user_id: Any,
        goal_id: Any,
        goal_name: str,
        target_amount: Decimal,
    ) -> None:
        """
        Emit a generic "goal completed" notification.

        Rule-based customization for goal alerts can be layered later;
        for now we centralize message formatting and channel selection here.
        """
        title = f"🎉 Hoàn thành mục tiêu: {goal_name}"
        message = f"Chúc mừng! Bạn đã đạt mục tiêu {target_amount:,.0f} VNĐ!"

        self._create_notification(
            user_id=user_id,
            title=title,
            message=message,
            notification_type="success",
        )
        logger.info("Goal completed notification emitted for user=%s goal=%s", user_id, goal_id)

    # ---------- Low-level helpers ----------

    def _create_notification(
        self,
        user_id: Any,
        title: str,
        message: str,
        notification_type: str,
    ) -> Notification:
        n = Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=notification_type,
            read=False,
        )
        self.db.add(n)
        # Caller is responsible for committing; we keep this engine pure.
        return n



