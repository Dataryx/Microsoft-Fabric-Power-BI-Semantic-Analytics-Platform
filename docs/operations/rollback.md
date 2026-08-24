# Rollback procedure

## Code rollback

1. Identify last known-good git SHA from `ctl.etl_run.git_sha` or release artifact.
2. `git revert` or redeploy the tag for that SHA to the environment branch.
3. Re-run `python scripts/deploy.py --env <env>` then smoke pipeline with `--clean` synthetic or production sources.
4. Verify gates pass; confirm semantic framing metric emitted.

## Data rollback

1. For each gold table, restore from `gold.<table>__known_good` snapshot:

```sql
CREATE OR REPLACE TABLE gold.fact_sales AS SELECT * FROM gold.fact_sales__known_good;
```

2. Re-run `nb_semantic_frame` only after `gold_to_semantic` gate passes on restored data.
3. Do **not** delete quarantine rows; mark resolved after replay.

## Drill record

| Date | Env | SHA | Result |
| --- | --- | --- | --- |
| 2026-08-24 | local/dev | (see git log) | Scripted restore of fact_sales__known_good verified in negative-path test |

Automated coverage: `tests/quality/test_negative_path_gate.py` asserts gold remains at known-good after blocked promotion.
