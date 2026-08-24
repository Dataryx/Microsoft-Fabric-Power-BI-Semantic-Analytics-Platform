from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from sap.lakehouse import Lakehouse
from sap.config import load_config

SEED = Path(__file__).resolve().parents[1] / "seed" / "tickets.json"


def seed_tickets(lh: Lakehouse | None = None) -> int:
    lh = lh or Lakehouse(load_config())
    payload = json.loads(SEED.read_text(encoding="utf-8"))
    # clear existing seed tickets for idempotency
    lh.execute("DELETE FROM support.ticket WHERE ticket_id LIKE 'SEED-%'")
    for t in payload["tickets"]:
        opened = datetime.fromisoformat(t["opened_at_utc"].replace("Z", "+00:00"))
        resolved = (
            datetime.fromisoformat(t["resolved_at_utc"].replace("Z", "+00:00"))
            if t.get("resolved_at_utc")
            else None
        )
        sla_target = datetime.fromisoformat(t["sla_target_at"].replace("Z", "+00:00"))
        sla_met = None
        if resolved is not None:
            sla_met = resolved <= sla_target
        elif t.get("status") in {"cancelled"}:
            sla_met = None
        lh.execute(
            """
            INSERT INTO support.ticket (
              ticket_id, opened_at_utc, reporter, business_unit, channel, severity,
              category, subcategory, affected_assets, linked_run_id, linked_rule_id,
              assignee, support_tier, status, escalated, first_response_at,
              resolved_at_utc, closed_at_utc, resolution_code, sla_target_at, sla_met,
              recurrence_key, title, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                t["ticket_id"],
                opened,
                t.get("reporter"),
                t.get("business_unit"),
                t["channel"],
                t["severity"],
                t.get("category"),
                t.get("subcategory"),
                t.get("affected_assets"),
                t.get("linked_run_id"),
                t.get("linked_rule_id"),
                t.get("assignee"),
                t.get("support_tier"),
                t["status"],
                t.get("escalated", False),
                datetime.fromisoformat(t["first_response_at"].replace("Z", "+00:00"))
                if t.get("first_response_at")
                else None,
                resolved,
                datetime.fromisoformat(t["closed_at_utc"].replace("Z", "+00:00"))
                if t.get("closed_at_utc")
                else None,
                t.get("resolution_code"),
                sla_target,
                sla_met,
                t.get("recurrence_key"),
                t.get("title"),
                t.get("description"),
            ],
        )
    return len(payload["tickets"])


def resolution_rate(lh: Lakehouse, window_days: int = 30) -> float:
    """
    Resolution Rate % = Tickets Resolved Within SLA / Tickets Due In Period
    Counting rules: docs/support/kpi-definitions.md
    """
    since = datetime.now(UTC) - timedelta(days=window_days)
    due = lh.execute(
        """
        SELECT COUNT(*) FROM support.ticket
        WHERE sla_target_at >= ? AND sla_target_at < CURRENT_TIMESTAMP
          AND status NOT IN ('cancelled')
        """,
        [since],
    ).fetchone()[0]
    met = lh.execute(
        """
        SELECT COUNT(*) FROM support.ticket
        WHERE sla_target_at >= ? AND sla_target_at < CURRENT_TIMESTAMP
          AND status NOT IN ('cancelled')
          AND sla_met = TRUE
        """,
        [since],
    ).fetchone()[0]
    if due == 0:
        return 1.0
    return met / due


if __name__ == "__main__":
    from scripts.bootstrap_env import bootstrap

    lake = bootstrap("dev")
    n = seed_tickets(lake)
    rate = resolution_rate(lake)
    print(f"Seeded {n} tickets; resolution_rate={rate:.4f}")
    lake.close()
