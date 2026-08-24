from __future__ import annotations

from sap.lakehouse import Lakehouse
from sap.logging_ops import RunContext


def run_semantic_frame(lh: Lakehouse, ctx: RunContext) -> None:
    """Record semantic model framing after gold gate success (Direct Lake framing analog)."""
    step = ctx.start_step("semantic_frame")
    # Local mock: mark framing watermark; live Fabric would refresh Direct Lake frame.
    count = lh.execute("SELECT COUNT(*) FROM gold.fact_sales").fetchone()[0]
    lh.execute(
        """
        INSERT INTO ops.metric_sample (metric_name, metric_value, dimensions_json, ts_utc)
        VALUES ('semantic_frame_fact_sales_rows', ?, '{"layer":"gold"}', CURRENT_TIMESTAMP)
        """,
        [float(count)],
    )
    ctx.end_step(step, "succeeded", rows_read=count, rows_written=0, message="framed")
    ctx.log("INFO", "SEMANTIC_FRAME_OK", "Semantic framing completed", {"rows": count})
