from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd

from sap.config import ROOT, load_config, load_source_registry
from sap.lakehouse import Lakehouse, git_sha, row_hash
from sap.logging_ops import RunContext


INGEST_META = ["_source_system", "_source_file", "_ingested_at_utc", "_batch_id", "_row_hash"]


def _resolve_files(datasets: Path, path_glob: str) -> list[Path]:
    return sorted(datasets.glob(path_glob))


def _get_watermark(lh: Lakehouse, source_id: str) -> str | None:
    row = lh.execute(
        "SELECT watermark_value FROM ctl.etl_watermark WHERE source_id = ?",
        [source_id],
    ).fetchone()
    return row[0] if row else None


def _set_watermark(lh: Lakehouse, source_id: str, value: str, batch_id: str, run_id: str) -> None:
    lh.execute(
        """
        INSERT INTO ctl.etl_watermark AS t
          (source_id, watermark_value, updated_at_utc, last_batch_id, last_run_id)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (source_id) DO UPDATE SET
          watermark_value = excluded.watermark_value,
          updated_at_utc = excluded.updated_at_utc,
          last_batch_id = excluded.last_batch_id,
          last_run_id = excluded.last_run_id
        """,
        [source_id, value, datetime.now(UTC), batch_id, run_id],
    )


def ingest_source(
    lh: Lakehouse,
    ctx: RunContext,
    source: dict[str, Any],
    datasets: Path,
    full_reload: bool = False,
) -> dict[str, Any]:
    source_id = source["source_id"]
    step_id = ctx.start_step(f"bronze_ingest:{source_id}")
    batch_id = str(uuid4())
    files = _resolve_files(datasets, source["path_glob"])
    # Skip deliberate schema-drift file in happy-path ingest
    files = [f for f in files if "schema_drift" not in f.name]
    if not files:
        ctx.end_step(step_id, "succeeded", message="no files")
        return {"source_id": source_id, "rows": 0, "batch_id": batch_id}

    frames: list[pd.DataFrame] = []
    watermark = None if full_reload else _get_watermark(lh, source_id)
    wm_col = source.get("watermark_column")

    for fpath in files:
        df = pd.read_csv(fpath)
        if watermark and wm_col and wm_col in df.columns:
            df = df[df[wm_col].astype(str) > str(watermark)]
        if df.empty:
            continue
        now = datetime.now(UTC).isoformat()
        records = []
        for rec in df.to_dict(orient="records"):
            meta = {
                "_source_system": source["source_system"],
                "_source_file": str(fpath.relative_to(datasets)).replace("\\", "/"),
                "_ingested_at_utc": now,
                "_batch_id": batch_id,
            }
            payload = {**rec, **meta}
            meta["_row_hash"] = row_hash(rec)
            records.append({**rec, **meta})
        frames.append(pd.DataFrame(records))

    if not frames:
        ctx.end_step(step_id, "succeeded", rows_read=0, rows_written=0)
        return {"source_id": source_id, "rows": 0, "batch_id": batch_id}

    out = pd.concat(frames, ignore_index=True)
    table = f"br_{source['object_name']}"
    mode = "overwrite" if full_reload or source["load_type"] == "full" else "append"

    if mode == "append" and lh.table_exists("bronze", table):
        # Idempotent append: skip existing row hashes for this natural key set
        existing_hashes = {
            r[0]
            for r in lh.execute(f"SELECT _row_hash FROM bronze.{table}").fetchall()
        }
        out = out[~out["_row_hash"].isin(existing_hashes)]
        if out.empty:
            ctx.end_step(step_id, "succeeded", rows_read=0, rows_written=0, message="idempotent skip")
            return {"source_id": source_id, "rows": 0, "batch_id": batch_id, "deduped": True}

    written = lh.write_df("bronze", table, out, mode=mode)

    new_wm = None
    if wm_col and wm_col in out.columns and len(out):
        new_wm = str(out[wm_col].astype(str).max())
        _set_watermark(lh, source_id, new_wm, batch_id, ctx.run_id)

    lh.execute(
        """
        INSERT INTO ctl.etl_batch_audit
          (batch_id, run_id, source_id, load_mode, rows_read, rows_written, rows_rejected,
           started_at_utc, ended_at_utc, status, git_sha)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, 'succeeded', ?)
        """,
        [
            batch_id,
            ctx.run_id,
            source_id,
            "full" if full_reload else source["load_type"],
            written,
            written,
            datetime.now(UTC),
            datetime.now(UTC),
            git_sha(),
        ],
    )
    ctx.end_step(step_id, "succeeded", rows_read=written, rows_written=written)
    ctx.log("INFO", "BRONZE_INGEST_OK", f"Ingested {source_id}", {"rows": written, "batch_id": batch_id})
    return {"source_id": source_id, "rows": written, "batch_id": batch_id, "table": table}


def run_bronze(
    lh: Lakehouse | None = None,
    full_reload: bool = False,
    run_id: str | None = None,
    ctx: RunContext | None = None,
) -> RunContext:
    cfg = load_config()
    lh = lh or Lakehouse(cfg)
    owns_run = ctx is None
    ctx = ctx or RunContext(lh, run_id=run_id, trigger="bronze")
    if owns_run:
        ctx.start()
    datasets = cfg.resolve_path("datasets")
    results = []
    try:
        for source in load_source_registry(cfg):
            if not source.get("enabled", True):
                continue
            results.append(ingest_source(lh, ctx, source, datasets, full_reload=full_reload))
        if owns_run:
            ctx.finish("succeeded")
    except Exception as exc:  # noqa: BLE001
        ctx.log("ERROR", "BRONZE_FAIL", str(exc))
        if owns_run:
            ctx.finish("failed")
        raise
    ctx.results = results  # type: ignore[attr-defined]
    return ctx


if __name__ == "__main__":
    run_bronze(full_reload=True)
    print("Bronze ingest complete")
