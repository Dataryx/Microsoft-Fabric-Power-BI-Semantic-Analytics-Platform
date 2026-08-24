# Direct Lake framing & query performance baseline

## Strategy

- Mode: **Direct Lake** over `gold.*` Delta tables (local mock: DuckDB + parquet snapshots).
- Framing runs only after `gold_to_semantic` gate passes (`nb_semantic_frame.py`).
- On gate failure, consumers remain on last successful frame / `__known_good` snapshot.

## Budget

| Metric | Target |
| --- | --- |
| p95 page render | < 3000 ms |
| Max visual query | < 5000 ms |
| Gold fact_sales framing | < 60 s for design volume |

## Baseline (local mock, 2026-08-24)

| Scenario | Rows | Observed |
| --- | --- | --- |
| Clean 3-day synthetic e2e | ~150 order lines | Pipeline < 20 s wall clock in CI-like run |
| Net Sales aggregate | full fact | < 50 ms (DuckDB) |
| Region-filtered RLS simulation | WEST+CANADA | < 50 ms |

Re-measure on every release; update this file with git SHA and capacity SKU when live.
