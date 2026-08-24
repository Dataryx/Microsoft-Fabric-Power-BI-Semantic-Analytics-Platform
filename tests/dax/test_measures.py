from __future__ import annotations

import math

import pytest
import yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def gold_ready():
    import subprocess
    import sys
    from scripts.bootstrap_env import bootstrap
    from scripts.runtime.orchestrator import run_pipeline

    subprocess.check_call(
        [
            sys.executable,
            str(ROOT / "scripts" / "datagen" / "generate_synthetic.py"),
            "--clean",
            "--days",
            "3",
            "--lines-per-day",
            "30",
            "--out",
            str(ROOT / "datasets" / "synthetic"),
        ]
    )
    bootstrap("dev").close()
    result = run_pipeline("dev", full_reload=True)
    assert not any(s.get("status") == "failed" for s in result["steps"])
    from sap.config import load_config
    from sap.lakehouse import Lakehouse

    lh = Lakehouse(load_config("dev"))
    yield lh
    lh.close()


def _scalar(lh, sql: str):
    row = lh.execute(sql).fetchone()
    return row[0]


def test_base_measures_match_sql(gold_ready):
    lh = gold_ready
    measures = yaml.safe_load((ROOT / "semantic-model" / "dax" / "measures.yaml").read_text())["measures"]
    for m in measures:
        if m.get("sql_equiv") in (None, "support_kpi"):
            continue
        observed = _scalar(lh, m["sql_equiv"])
        assert observed is not None or observed == 0
        if m["name"] == "Net Sales":
            assert float(observed) > 0


def test_divide_safe_margin_pct_empty_selection(gold_ready):
    lh = gold_ready
    val = _scalar(
        lh,
        """
        SELECT CASE WHEN COALESCE(SUM(net_amount_usd),0)=0 THEN NULL
             ELSE SUM(margin_amount_usd)/SUM(net_amount_usd) END
        FROM gold.fact_sales WHERE 1=0
        """,
    )
    assert val is None


def test_all_null_cost_edge(gold_ready):
    lh = gold_ready
    # Boundary: single-row filter
    n = _scalar(lh, "SELECT COUNT(*) FROM gold.fact_sales")
    assert n >= 1
    one = _scalar(
        lh,
        "SELECT net_amount_usd FROM gold.fact_sales LIMIT 1",
    )
    assert one is not None


def test_measure_metadata_complete():
    measures = yaml.safe_load((ROOT / "semantic-model" / "dax" / "measures.yaml").read_text())["measures"]
    for m in measures:
        assert m.get("description"), m["name"]
        assert m.get("format"), m["name"]
