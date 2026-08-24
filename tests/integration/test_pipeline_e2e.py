from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _gen(clean: bool = True) -> None:
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "datagen" / "generate_synthetic.py"),
        "--out",
        str(ROOT / "datasets" / "synthetic"),
        "--days",
        "3",
        "--lines-per-day",
        "50",
    ]
    if clean:
        cmd.append("--clean")
    subprocess.check_call(cmd, cwd=ROOT)


def test_raw_to_silver_e2e():
    _gen(clean=True)
    from scripts.bootstrap_env import bootstrap
    from scripts.runtime.orchestrator import run_pipeline

    lh = bootstrap("dev")
    lh.close()
    result = run_pipeline("dev", full_reload=True, stop_after="silver")
    assert any(s["name"] == "silver" and s["status"] == "succeeded" for s in result["steps"])


def test_full_clean_pipeline_to_gold():
    _gen(clean=True)
    from scripts.bootstrap_env import bootstrap
    from scripts.runtime.orchestrator import run_pipeline
    from sap.lakehouse import Lakehouse
    from sap.config import load_config

    bootstrap("dev").close()
    result = run_pipeline("dev", full_reload=True)
    assert result.get("status") == "succeeded" or all(
        s["status"] == "succeeded" for s in result["steps"] if s["name"] != "gate_bronze_silver"
    )
    # stronger: final status
    failed_gates = [s for s in result["steps"] if s.get("status") == "failed"]
    assert not failed_gates, failed_gates
    lh = Lakehouse(load_config("dev"))
    n = lh.execute("SELECT COUNT(*) FROM gold.fact_sales").fetchone()[0]
    assert n > 0
    lh.close()
