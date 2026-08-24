from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_ols_store_associate_hides_cost_and_margin():
    ols = json.loads((ROOT / "semantic-model" / "roles" / "ols.json").read_text())
    hidden = set(ols["roles"]["Store Associate"]["ols_hidden_measures"])
    assert "Cost Amount" in hidden
    assert "Margin Amount" in hidden
    assert "Cost Amount" not in ols["roles"]["Executive"]["ols_hidden_measures"]


def test_rls_regional_manager_scoped():
    from sap.config import load_config
    from sap.lakehouse import Lakehouse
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
            "2",
            "--lines-per-day",
            "20",
        ],
        cwd=ROOT,
    )
    bootstrap("dev").close()
    run_pipeline("dev", full_reload=True)

    lh = Lakehouse(load_config("dev"))
    # Simulate RLS for mgr.west@contoso.com → WEST + CANADA
    regions = {
        r[0]
        for r in lh.execute(
            """
            SELECT bur.region_code
            FROM gold.bridge_user_region bur
            JOIN gold.dim_security_user u ON u.user_key = bur.user_key
            WHERE u.user_upn = 'mgr.west@contoso.com'
            """
        ).fetchall()
    }
    assert regions == {"WEST", "CANADA"}
    visible_stores = lh.execute(
        f"""
        SELECT COUNT(*) FROM gold.dim_store
        WHERE is_current AND region_code IN ({",".join("?" for _ in regions)})
        """,
        list(regions),
    ).fetchone()[0]
    total_current = lh.execute(
        "SELECT COUNT(*) FROM gold.dim_store WHERE is_current AND store_key <> -1"
    ).fetchone()[0]
    assert visible_stores < total_current
    assert visible_stores >= 1
    lh.close()
