# KEDB-001 — Net amount identity failure

## Symptom

Gate `silver_to_gold` fails rule `SL_SALES_BIZ_001`.

## Diagnostic steps

1. Inspect `qa.quality_results` for rule_id
2. Sample `silver_quarantine.entity` payloads
3. Compare `net_amount_usd` vs `gross_amount_usd - discount_amount_usd`

## Workaround

Keep last known-good gold; do not force semantic refresh.

## Permanent fix status

Source POS feed bug under investigation; prefer automated quarantine + rule (done).
