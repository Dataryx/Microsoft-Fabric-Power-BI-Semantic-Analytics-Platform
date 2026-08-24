from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sap.lakehouse import Lakehouse
from sap.logging_ops import RunContext

SEVERITY_SLA = {
    "Sev1": timedelta(hours=4),
    "Sev2": timedelta(days=1),
    "Sev3": timedelta(days=3),
    "Sev4": timedelta(days=10),
}

GATE_SEVERITY = {
    "bronze_to_silver": "Sev2",
    "silver_to_gold": "Sev2",
    "gold_to_semantic": "Sev1",
    "pre_release": "Sev2",
}


def create_ticket_from_gate_failure(
    lh: Lakehouse,
    ctx: RunContext,
    gate_name: str,
    blocking_results: list[Any],
) -> str:
    """Auto-intake: blocking gate failure creates a correctly classified ticket."""
    rule_ids = ",".join(sorted({r.rule_id for r in blocking_results})) or "UNKNOWN"
    recurrence_key = f"gate:{gate_name}:{rule_ids}"
    # Deduplicate open tickets
    existing = lh.execute(
        """
        SELECT ticket_id FROM support.ticket
        WHERE recurrence_key = ? AND status IN ('open', 'in_progress', 'escalated')
        LIMIT 1
        """,
        [recurrence_key],
    ).fetchone()
    if existing:
        return existing[0]

    severity = GATE_SEVERITY.get(gate_name, "Sev2")
    now = datetime.now(UTC)
    ticket_id = f"INC-{uuid4().hex[:8].upper()}"
    sla_target = now + SEVERITY_SLA[severity]
    title = f"Blocking gate failure: {gate_name}"
    description = f"Rules: {rule_ids}. Run: {ctx.run_id}."
    lh.execute(
        """
        INSERT INTO support.ticket (
          ticket_id, opened_at_utc, reporter, business_unit, channel, severity,
          category, subcategory, affected_assets, linked_run_id, linked_rule_id,
          assignee, support_tier, status, escalated, sla_target_at, recurrence_key,
          title, description
        ) VALUES (?, ?, 'system', 'DataPlatform', 'automated', ?, 'data_quality', ?, ?, ?, ?,
                  'L1-Queue', 'L1', 'open', FALSE, ?, ?, ?, ?)
        """,
        [
            ticket_id,
            now,
            severity,
            gate_name,
            gate_name,
            ctx.run_id,
            rule_ids.split(",")[0],
            sla_target,
            recurrence_key,
            title,
            description,
        ],
    )
    ctx.log(
        "ERROR",
        "TICKET_OPENED",
        f"Opened {ticket_id}",
        {"ticket_id": ticket_id, "severity": severity, "gate": gate_name},
    )
    return ticket_id
