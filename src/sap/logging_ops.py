from __future__ import annotations

import json
from typing import Any

import structlog

from sap.lakehouse import Lakehouse, git_sha, new_run_id, utc_now

logger = structlog.get_logger()


class RunContext:
    def __init__(self, lh: Lakehouse, run_id: str | None = None, trigger: str = "manual"):
        self.lh = lh
        self.run_id = run_id or new_run_id()
        self.trigger = trigger
        self.git_sha = git_sha()
        self.started_at = utc_now()
        self.status = "running"

    def start(self) -> None:
        self.lh.execute(
            """
            INSERT INTO ctl.etl_run
              (run_id, trigger_type, status, started_at_utc, git_sha)
            VALUES (?, ?, 'running', ?, ?)
            """,
            [self.run_id, self.trigger, self.started_at, self.git_sha],
        )
        self.log("INFO", "RUN_START", f"Run {self.run_id} started", {"trigger": self.trigger})

    def finish(self, status: str) -> None:
        self.status = status
        self.lh.execute(
            """
            UPDATE ctl.etl_run
            SET status = ?, ended_at_utc = ?,
                duration_ms = date_diff('millisecond', started_at_utc, ?)
            WHERE run_id = ?
            """,
            [status, utc_now(), utc_now(), self.run_id],
        )
        self.log("INFO", "RUN_END", f"Run {self.run_id} ended with {status}", {"status": status})

    def start_step(self, step: str) -> str:
        step_id = new_run_id()
        self.lh.execute(
            """
            INSERT INTO ctl.etl_run_step
              (step_id, run_id, step_name, status, started_at_utc)
            VALUES (?, ?, ?, 'running', ?)
            """,
            [step_id, self.run_id, step, utc_now()],
        )
        return step_id

    def end_step(
        self,
        step_id: str,
        status: str,
        rows_read: int = 0,
        rows_written: int = 0,
        rows_rejected: int = 0,
        message: str | None = None,
    ) -> None:
        self.lh.execute(
            """
            UPDATE ctl.etl_run_step
            SET status = ?, ended_at_utc = ?, rows_read = ?, rows_written = ?,
                rows_rejected = ?, message = ?,
                duration_ms = date_diff('millisecond', started_at_utc, ?)
            WHERE step_id = ?
            """,
            [
                status,
                utc_now(),
                rows_read,
                rows_written,
                rows_rejected,
                message,
                utc_now(),
                step_id,
            ],
        )

    def log(
        self,
        severity: str,
        code: str,
        message: str,
        context: dict[str, Any] | None = None,
        step: str | None = None,
    ) -> None:
        ctx = context or {}
        self.lh.execute(
            """
            INSERT INTO ops.structured_log
              (run_id, step, severity, code, message, context_json, ts_utc)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                self.run_id,
                step,
                severity,
                code,
                message,
                json.dumps(ctx, default=str),
                utc_now(),
            ],
        )
        getattr(logger, severity.lower(), logger.info)(
            message, run_id=self.run_id, code=code, **ctx
        )
