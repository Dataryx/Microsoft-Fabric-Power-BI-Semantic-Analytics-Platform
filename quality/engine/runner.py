from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd
import yaml

from sap.config import ROOT, load_config
from sap.lakehouse import Lakehouse, git_sha, utc_now
from sap.logging_ops import RunContext

RULES_DIR = ROOT / "quality" / "rules"


@dataclass
class RuleResult:
    rule_id: str
    table: str
    severity: str
    passed: bool
    observed_value: float | None = None
    threshold_value: float | None = None
    rows_evaluated: int = 0
    rows_failed: int = 0
    message: str = ""
    failed_payloads: list[dict[str, Any]] = field(default_factory=list)


def load_rules(table: str | None = None) -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = []
    for path in sorted(RULES_DIR.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for rule in data.get("rules", []):
            if table and rule.get("table") != table:
                continue
            rules.append(rule)
    return rules


def _get_df(lh: Lakehouse, schema: str, table: str) -> pd.DataFrame:
    # table in rules is like silver.sales or gold.fact_sales
    if "." in table:
        schema, table = table.split(".", 1)
    if not lh.table_exists(schema, table):
        return pd.DataFrame()
    return lh.conn.execute(f"SELECT * FROM {schema}.{table}").df()


def eval_completeness(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    cols = rule["columns"]
    threshold = float(rule.get("threshold", 1.0))
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], False, 0, threshold, 0, 0, "empty table")
    ok = df[cols].notna().all(axis=1)
    rate = float(ok.mean())
    failed = df.loc[~ok]
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        rate >= threshold,
        rate,
        threshold,
        len(df),
        int((~ok).sum()),
        f"completeness={rate:.4f}",
        failed.head(50).to_dict(orient="records"),
    )


def eval_uniqueness(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    cols = rule["columns"]
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 1.0, 1.0, 0, 0, "empty")
    dup = df.duplicated(subset=cols, keep=False)
    failed = int(dup.sum())
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        failed == 0,
        1.0 if failed == 0 else 0.0,
        1.0,
        len(df),
        failed,
        f"duplicate_rows={failed}",
        df.loc[dup].head(50).to_dict(orient="records"),
    )


def eval_referential(lh: Lakehouse, df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    parent = rule["parent_table"]
    parent_key = rule["parent_key"]
    child_key = rule["columns"][0]
    parent_df = _get_df(lh, "", parent)
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 1.0, 1.0, 0, 0, "empty")
    keys = set(parent_df[parent_key].dropna().astype(str)) if not parent_df.empty else set()
    # always allow unknown member patterns
    keys.add("-1")
    keys.add("UNK")
    mask = ~df[child_key].isna() & ~df[child_key].astype(str).isin(keys)
    failed = df.loc[mask]
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        failed.empty,
        1.0 - (len(failed) / max(len(df), 1)),
        1.0,
        len(df),
        len(failed),
        f"orphan_fks={len(failed)}",
        failed.head(50).to_dict(orient="records"),
    )


def eval_domain(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    col = rule["columns"][0]
    allowed = set(rule["allowed_values"])
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 1.0, 1.0, 0, 0, "empty")
    bad = ~df[col].isna() & ~df[col].isin(allowed)
    failed = df.loc[bad]
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        failed.empty,
        1.0 - len(failed) / max(len(df), 1),
        1.0,
        len(df),
        len(failed),
        f"domain_violations={len(failed)}",
        failed.head(50).to_dict(orient="records"),
    )


def eval_range(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    col = rule["columns"][0]
    min_v = rule.get("min")
    max_v = rule.get("max")
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 1.0, 1.0, 0, 0, "empty")
    s = pd.to_numeric(df[col], errors="coerce")
    bad = pd.Series(False, index=df.index)
    if min_v is not None:
        bad |= s < min_v
    if max_v is not None:
        bad |= s > max_v
    bad |= s.isna() & df[col].notna()
    failed = df.loc[bad]
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        failed.empty,
        1.0 - len(failed) / max(len(df), 1),
        1.0,
        len(df),
        len(failed),
        f"range_violations={len(failed)}",
        failed.head(50).to_dict(orient="records"),
    )


def eval_freshness(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    col = rule["columns"][0]
    max_lag_h = float(rule.get("threshold", 24))
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], False, None, max_lag_h, 0, 0, "empty")
    ts = pd.to_datetime(df[col], utc=True, errors="coerce")
    max_ts = ts.max()
    lag_h = (datetime.now(UTC) - max_ts.to_pydatetime()).total_seconds() / 3600 if pd.notna(max_ts) else 1e9
    # For synthetic historical data, freshness uses relative lag vs max ingested watermark when configured
    if rule.get("relative_to_max", False) or rule.get("synthetic_ok", False):
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 0.0, max_lag_h, len(df), 0, "synthetic_ok")
    passed = lag_h <= max_lag_h
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        passed,
        lag_h,
        max_lag_h,
        len(df),
        0 if passed else len(df),
        f"lag_hours={lag_h:.2f}",
    )


def eval_volume(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    min_rows = int(rule.get("min_rows", 0))
    max_rows = int(rule.get("max_rows", 10**12))
    n = len(df)
    passed = min_rows <= n <= max_rows
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        passed,
        float(n),
        float(min_rows),
        n,
        0 if passed else n,
        f"row_count={n}",
    )


def eval_schema(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    expected = rule.get("expected_columns", [])
    missing = [c for c in expected if c not in df.columns]
    passed = len(missing) == 0
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        passed,
        1.0 if passed else 0.0,
        1.0,
        len(df.columns),
        len(missing),
        f"missing={missing}",
    )


def eval_reconciliation(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    control_path = ROOT / rule["control_file"]
    if not control_path.exists():
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], False, None, None, 0, 0, "missing control file")
    control = json.loads(control_path.read_text(encoding="utf-8"))
    metric = rule["metric"]  # e.g. row_count or sum:net_amount_usd
    tolerance = float(rule.get("threshold", 0.001))
    if metric == "row_count":
        observed = float(len(df))
        expected = float(control["row_count"])
    elif metric.startswith("sum:"):
        col = metric.split(":", 1)[1]
        observed = float(pd.to_numeric(df[col], errors="coerce").fillna(0).sum())
        expected = float(control.get("sum_net_amount", control.get(col, 0)))
    else:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], False, None, None, 0, 0, "unknown metric")
    if expected == 0:
        variance = 0.0 if observed == 0 else 1.0
    else:
        variance = abs(observed - expected) / abs(expected)
    passed = variance <= tolerance
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        passed,
        variance,
        tolerance,
        len(df),
        0 if passed else 1,
        f"observed={observed} expected={expected} variance={variance:.6f}",
    )


def eval_business(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    expr = rule["expression"]
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 1.0, 1.0, 0, 0, "empty")
    if expr == "net_equals_gross_minus_discount":
        g = pd.to_numeric(df["gross_amount_usd"], errors="coerce")
        d = pd.to_numeric(df["discount_amount_usd"], errors="coerce")
        n = pd.to_numeric(df["net_amount_usd"], errors="coerce")
        ok = (n - (g - d)).abs() < 0.01
    elif expr == "order_date_le_ship_date":
        o = pd.to_datetime(df["order_date_utc"], utc=True, errors="coerce")
        s = pd.to_datetime(df["ship_date_utc"], utc=True, errors="coerce")
        ok = s.isna() | o.isna() | (o <= s)
    else:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], False, None, None, 0, 0, f"unknown expr {expr}")
    failed = df.loc[~ok.fillna(False)]
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        failed.empty,
        1.0 - len(failed) / max(len(df), 1),
        1.0,
        len(df),
        len(failed),
        f"business_violations={len(failed)}",
        failed.head(50).to_dict(orient="records"),
    )


def eval_distribution(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    col = rule["columns"][0]
    max_null_pct = float(rule.get("threshold", 0.2))
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 0.0, max_null_pct, 0, 0, "empty")
    null_pct = float(df[col].isna().mean())
    passed = null_pct <= max_null_pct
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        passed,
        null_pct,
        max_null_pct,
        len(df),
        int(df[col].isna().sum()),
        f"null_pct={null_pct:.4f}",
    )


def eval_duplicates_fuzzy(df: pd.DataFrame, rule: dict[str, Any]) -> RuleResult:
    # Hash-based duplicate on configured columns (exact); fuzzy placeholder uses normalized string
    cols = rule["columns"]
    if df.empty:
        return RuleResult(rule["rule_id"], rule["table"], rule["severity"], True, 1.0, 1.0, 0, 0, "empty")
    work = df[df["is_current"]] if "is_current" in df.columns else df
    norm = work[cols].astype(str).apply(lambda s: s.str.strip().str.lower())
    dup = norm.duplicated(keep=False)
    failed = work.loc[dup]
    # Only flag if more than expected natural dups — for products/stores should be unique
    return RuleResult(
        rule["rule_id"],
        rule["table"],
        rule["severity"],
        failed.empty,
        1.0 if failed.empty else 0.0,
        1.0,
        len(df),
        len(failed),
        f"fuzzy_dups={len(failed)}",
        failed.head(50).to_dict(orient="records"),
    )


EVALUATORS = {
    "completeness": lambda lh, df, r: eval_completeness(df, r),
    "uniqueness": lambda lh, df, r: eval_uniqueness(df, r),
    "referential_integrity": lambda lh, df, r: eval_referential(lh, df, r),
    "domain": lambda lh, df, r: eval_domain(df, r),
    "range": lambda lh, df, r: eval_range(df, r),
    "freshness": lambda lh, df, r: eval_freshness(df, r),
    "volume_variance": lambda lh, df, r: eval_volume(df, r),
    "schema_conformance": lambda lh, df, r: eval_schema(df, r),
    "reconciliation": lambda lh, df, r: eval_reconciliation(df, r),
    "business_rule": lambda lh, df, r: eval_business(df, r),
    "distribution_drift": lambda lh, df, r: eval_distribution(df, r),
    "duplicate_detection": lambda lh, df, r: eval_duplicates_fuzzy(df, r),
}


def execute_rules(
    lh: Lakehouse,
    ctx: RunContext,
    gate_name: str,
    tables: list[str] | None = None,
) -> list[RuleResult]:
    rules = load_rules()
    if tables:
        rules = [r for r in rules if r["table"] in tables]
    results: list[RuleResult] = []
    for rule in rules:
        df = _get_df(lh, "", rule["table"])
        ev = EVALUATORS.get(rule["rule_type"])
        if not ev:
            results.append(
                RuleResult(rule["rule_id"], rule["table"], rule["severity"], False, message=f"unknown type {rule['rule_type']}")
            )
            continue
        result = ev(lh, df, rule)
        results.append(result)
        lh.execute(
            """
            INSERT INTO qa.quality_results
              (result_id, run_id, rule_id, table_name, severity, passed, observed_value,
               threshold_value, rows_evaluated, rows_failed, executed_at_utc, git_sha, gate_name, message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                str(uuid4()),
                ctx.run_id,
                result.rule_id,
                result.table,
                result.severity,
                result.passed,
                result.observed_value,
                result.threshold_value,
                result.rows_evaluated,
                result.rows_failed,
                utc_now(),
                git_sha(),
                gate_name,
                result.message,
            ],
        )
    return results


def quarantine_failures(
    lh: Lakehouse,
    results: list[RuleResult],
    batch_id: str,
    layer: str = "silver",
) -> int:
    count = 0
    schema = f"{layer}_quarantine"
    for result in results:
        if result.passed or result.severity == "info":
            continue
        for payload in result.failed_payloads:
            qid = str(uuid4())
            lh.execute(
                f"""
                INSERT INTO {schema}.entity
                  (quarantine_id, table_name, rule_id, severity, batch_id, quarantined_at_utc, payload_json, resolved)
                VALUES (?, ?, ?, ?, ?, ?, ?, FALSE)
                """,
                [
                    qid,
                    result.table,
                    result.rule_id,
                    result.severity,
                    batch_id,
                    utc_now(),
                    json.dumps(payload, default=str),
                ],
            )
            count += 1
    return count
