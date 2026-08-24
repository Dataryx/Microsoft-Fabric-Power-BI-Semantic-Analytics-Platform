"""# RB-GATE-001 — Bronze to Silver gate blocked

## Symptom
Gate `bronze_to_silver` status=failed; pipeline stops before silver.

## Impact
Silver/gold not updated; consumers see last known-good gold.

## Diagnosis
1. Open `.local/artifacts/quality/gate_bronze_to_silver_*.json`
2. Query `qa.quality_results` for the run_id
3. Inspect `bronze_quarantine` / `silver_quarantine.entity`

## Remediation
1. Fix source feed or contract
2. Replay batch via watermark rollback (docs/operations/backfill.md)
3. Re-run pipeline

## Verification
Gate artifact status=passed; no new blocking rows.

## Escalation
L2 platform engineering — on-call
"""
