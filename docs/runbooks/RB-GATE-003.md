"""# RB-GATE-003 — Gold to Semantic gate blocked

## Symptom
Gold curated but semantic framing skipped.

## Impact
Reports intentionally held on last framed known-good data.

## Diagnosis
Inspect gold rule failures; confirm `__known_good` snapshots exist.

## Remediation
Repair gold; do not force refresh. Framing only after gate pass.

## Verification
`ops.metric_sample` shows new `semantic_frame_fact_sales_rows` after healthy run.

## Escalation
L2 semantic model owner
"""
