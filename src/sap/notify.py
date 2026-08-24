from __future__ import annotations

import json
import os
from typing import Any

import structlog

from sap.lakehouse import Lakehouse, utc_now

logger = structlog.get_logger()


class Notifier:
    """Notification sink. Default: structured log. Optional webhook via env."""

    def __init__(self, lh: Lakehouse, config: dict[str, Any] | None = None):
        self.lh = lh
        self.config = config or {}
        self.sink = os.environ.get("NOTIFY_SINK", "log")

    def emit(
        self,
        severity: str,
        title: str,
        body: str,
        runbook: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        payload = {
            "severity": severity,
            "title": title,
            "body": body,
            "runbook": runbook,
            "context": context or {},
            "ts_utc": utc_now().isoformat(),
        }
        self.lh.execute(
            """
            INSERT INTO ops.alert_event
              (severity, title, body, runbook, context_json, ts_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                severity,
                title,
                body,
                runbook,
                json.dumps(payload["context"], default=str),
                utc_now(),
            ],
        )
        logger.warning("alert_emitted", **payload)
        if self.sink == "webhook":
            url = os.environ.get("TEAMS_WEBHOOK_URL")
            if url:
                try:
                    import httpx

                    httpx.post(url, json={"text": f"[{severity}] {title}\n{body}\nRunbook: {runbook}"}, timeout=10)
                except Exception as exc:  # noqa: BLE001
                    logger.error("webhook_failed", error=str(exc))
