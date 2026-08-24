from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from quality.engine.runner import execute_rules, quarantine_failures
from sap.config import load_config
from sap.lakehouse import Lakehouse, git_sha, utc_now
from sap.logging_ops import RunContext
from support.automation.intake import create_ticket_from_gate_failure

GATE_SCOPE = {
    "source_to_bronze": [
        # schema checks on landing files handled separately; catalog bronze tables optional
    ],
    "bronze_to_silver": [
        "bronze.br_order_lines",
        "bronze.br_stores",
        "bronze.br_products",
        "bronze.br_customers",
    ],
    "silver_to_gold": [
        "silver.sales",
        "silver.store",
        "silver.product",
        "silver.customer",
        "silver.inventory_snapshot",
    ],
    "gold_to_semantic": [
        "gold.fact_sales",
        "gold.dim_store",
        "gold.dim_product",
        "gold.dim_customer",
        "gold.dim_date",
        "gold.fact_inventory_snapshot",
    ],
    "pre_release": [
        "gold.fact_sales",
        "gold.dim_store",
        "gold.dim_product",
    ],
}


def run_gate(lh: Lakehouse, ctx: RunContext, gate_name: str) -> dict[str, Any]:
    cfg = load_config()
    tables = GATE_SCOPE.get(gate_name, [])
    results = execute_rules(lh, ctx, gate_name, tables=tables or None)
    # If no rules match tables yet, treat as pass for empty scope
    blocking = [r for r in results if not r.passed and r.severity == "blocking"]
    warnings = [r for r in results if not r.passed and r.severity == "warning"]

    layer = "silver"
    if gate_name.startswith("bronze"):
        layer = "bronze"
    elif gate_name.startswith("silver"):
        layer = "silver"
    elif gate_name.startswith("gold") or gate_name == "pre_release":
        layer = "gold"

    qcount = quarantine_failures(lh, [r for r in results if not r.passed], ctx.run_id, layer=layer)

    status = "failed" if blocking else "passed"
    artifact_dir = cfg.resolve_path("quality_artifacts")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact = artifact_dir / f"gate_{gate_name}_{ctx.run_id}.json"
    payload = {
        "gate": gate_name,
        "run_id": ctx.run_id,
        "status": status,
        "blocking_failures": len(blocking),
        "warning_failures": len(warnings),
        "quarantined_rows": qcount,
        "results": [
            {
                "rule_id": r.rule_id,
                "table": r.table,
                "severity": r.severity,
                "passed": r.passed,
                "message": r.message,
                "rows_failed": r.rows_failed,
            }
            for r in results
        ],
        "git_sha": git_sha(),
        "executed_at_utc": utc_now().isoformat(),
    }
    artifact.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lh.execute(
        """
        INSERT INTO qa.gate_outcome
          (gate_id, run_id, gate_name, status, blocking_failures, warning_failures,
           artifact_path, executed_at_utc, git_sha)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            str(uuid4()),
            ctx.run_id,
            gate_name,
            status,
            len(blocking),
            len(warnings),
            str(artifact),
            utc_now(),
            git_sha(),
        ],
    )

    ctx.log(
        "ERROR" if status == "failed" else "INFO",
        "GATE_RESULT",
        f"Gate {gate_name} {status}",
        {"blocking": len(blocking), "warnings": len(warnings), "artifact": str(artifact)},
        step=gate_name,
    )

    if status == "failed":
        create_ticket_from_gate_failure(lh, ctx, gate_name, blocking)

    return payload
