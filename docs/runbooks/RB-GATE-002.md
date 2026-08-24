"""# RB-GATE-002 — Silver to Gold gate blocked

## Symptom
Gate `silver_to_gold` failed; gold not promoted.

## Impact
Certified semantic model continues serving prior known-good gold snapshot.

## Diagnosis
Query `qa.gate_outcome` and `qa.quality_results`; review quarantined payloads.

## Remediation
Fix silver conformance or source data; replay quarantined rows; re-run from silver.

## Verification
`gold.fact_sales` row count equals `gold.fact_sales__known_good`; new run passes gate.

## Escalation
L2; Sev1 if executive report impact → L3
"""
