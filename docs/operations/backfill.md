# Backfill and replay

## Watermark rollback

```sql
UPDATE ctl.etl_watermark
SET watermark_value = '<prior_iso>',
    updated_at_utc = CURRENT_TIMESTAMP
WHERE source_id = '<source_id>';
```

Re-run bronze for that source with incremental mode; idempotent `_row_hash` skip prevents duplicates.

## Batch replay by `_batch_id`

1. Select quarantined rows for `batch_id`.
2. Fix payload; write corrected file to landing.
3. Mark quarantine `resolved = TRUE`.
4. Re-run pipeline; confirm gate pass and no duplicate business keys.

## Full reload

`run_pipeline(env, full_reload=True)` overwrites full-load sources and rebuilds layers under gates.
