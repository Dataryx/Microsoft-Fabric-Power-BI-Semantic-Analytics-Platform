from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sap.lakehouse import Lakehouse


def escalate_at_risk(lh: Lakehouse, budget_pcts: list[float] | None = None) -> list[str]:
    """Time-based auto-escalation when response/resolution SLA budget consumed."""
    budget_pcts = budget_pcts or [0.5, 0.8]
    now = datetime.now(UTC)
    rows = lh.execute(
        """
        SELECT ticket_id, opened_at_utc, sla_target_at, escalated, severity, status
        FROM support.ticket
        WHERE status IN ('open', 'in_progress') AND sla_target_at IS NOT NULL
        """
    ).fetchall()
    escalated_ids: list[str] = []
    for ticket_id, opened, target, already, severity, status in rows:
        total = (target - opened).total_seconds()
        if total <= 0:
            continue
        used = (now - opened).total_seconds() / total
        if used >= min(budget_pcts) and not already:
            lh.execute(
                """
                UPDATE support.ticket
                SET escalated = TRUE, escalated_at_utc = ?, support_tier = 'L2', status = 'escalated'
                WHERE ticket_id = ?
                """,
                [now, ticket_id],
            )
            escalated_ids.append(ticket_id)
    return escalated_ids


def open_problem_if_threshold(
    lh: Lakehouse,
    recurrence_key: str,
    threshold: int = 3,
    window_days: int = 30,
) -> str | None:
    count = lh.execute(
        """
        SELECT COUNT(*) FROM support.ticket
        WHERE recurrence_key = ?
          AND opened_at_utc >= CURRENT_TIMESTAMP - (? * INTERVAL '1 day')
        """,
        [recurrence_key, window_days],
    ).fetchone()[0]
    if count < threshold:
        return None
    existing = lh.execute(
        "SELECT problem_id FROM support.problem WHERE recurrence_key = ? AND status = 'open'",
        [recurrence_key],
    ).fetchone()
    if existing:
        return existing[0]
    pid = f"PRB-{uuid4().hex[:8].upper()}"
    lh.execute(
        """
        INSERT INTO support.problem
          (problem_id, recurrence_key, opened_at_utc, status, occurrence_count, permanent_fix)
        VALUES (?, ?, CURRENT_TIMESTAMP, 'open', ?, 'Prefer new quality rule / gate / monitor')
        """,
        [pid, recurrence_key, count],
    )
    return pid
