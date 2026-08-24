from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _gen(clean: bool) -> None:
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "datagen" / "generate_synthetic.py"),
        "--out",
        str(ROOT / "datasets" / "synthetic"),
        "--days",
        "3",
        "--lines-per-day",
        "40",
    ]
    if clean:
        cmd.append("--clean")
    subprocess.check_call(cmd, cwd=ROOT)


def test_blocking_gate_preserves_known_good_and_opens_ticket():
    """Negative path: defects must not publish; prior gold retained; ticket opened."""
    from scripts.bootstrap_env import bootstrap
    from scripts.runtime.orchestrator import run_pipeline
    from sap.config import load_config
    from sap.lakehouse import Lakehouse

    # 1) Establish known-good gold with clean data
    _gen(clean=True)
    bootstrap("dev").close()
    clean_result = run_pipeline("dev", full_reload=True)
    assert not any(s.get("status") == "failed" for s in clean_result["steps"]), clean_result

    lh = Lakehouse(load_config("dev"))
    known_good_count = lh.execute("SELECT COUNT(*) FROM gold.fact_sales").fetchone()[0]
    assert known_good_count > 0
    kg_table = lh.execute(
        "SELECT COUNT(*) FROM gold.fact_sales__known_good"
    ).fetchone()[0]
    assert kg_table == known_good_count
    lh.close()

    # 2) Inject defects and re-run
    _gen(clean=False)
    bad_result = run_pipeline("dev", full_reload=True)
    assert any(s.get("status") == "failed" for s in bad_result["steps"]), bad_result
    silver_gate = next(s for s in bad_result["steps"] if s["name"] == "gate_silver_gold")
    assert silver_gate["status"] == "failed"
    assert silver_gate["blocking_failures"] >= 1

    lh = Lakehouse(load_config("dev"))
    # Gold must still equal known-good snapshot (not promoted)
    current = lh.execute("SELECT COUNT(*) FROM gold.fact_sales").fetchone()[0]
    snapshot = lh.execute("SELECT COUNT(*) FROM gold.fact_sales__known_good").fetchone()[0]
    assert current == snapshot == known_good_count

    q = lh.execute(
        "SELECT COUNT(*) FROM silver_quarantine.entity WHERE resolved = FALSE"
    ).fetchone()[0]
    assert q >= 1

    alerts = lh.execute("SELECT COUNT(*) FROM ops.alert_event").fetchone()[0]
    assert alerts >= 1

    tickets = lh.execute(
        """
        SELECT ticket_id, severity, channel, linked_run_id, status
        FROM support.ticket
        WHERE channel = 'automated' AND category = 'data_quality'
        ORDER BY opened_at_utc DESC LIMIT 1
        """
    ).fetchall()
    assert tickets, "expected auto-created ticket"
    ticket = tickets[0]
    assert ticket[1] in {"Sev1", "Sev2"}
    assert ticket[2] == "automated"
    assert ticket[4] == "open"
    lh.close()
