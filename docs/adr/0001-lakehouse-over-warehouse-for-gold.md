# ADR 0001 — Lakehouse Delta for gold curated tables

## Status

Accepted

## Context

Gold curated dimensional tables can live in a Fabric Warehouse or a Lakehouse (Delta). The semantic model may use Import, DirectQuery, or Direct Lake.

## Decision

Store bronze/silver/gold **business data** as Delta tables in a **Lakehouse**. Use Direct Lake for the semantic model. Keep control, quality, and support metadata queryable via SQL views (Warehouse or Lakehouse SQL endpoint). Locally, DuckDB mirrors the same schema names.

## Alternatives considered

1. **Warehouse-only gold + Import model** — strong T-SQL, but loses Direct Lake framing and adds refresh cost.
2. **Lakehouse + DirectQuery** — always fresh but unpredictable query latency vs budget.
3. **Warehouse + Direct Lake** — not supported; Direct Lake requires Lakehouse Delta.

## Consequences

- Partitioning, OPTIMIZE/VACUUM, V-Order become first-class ops jobs.
- T-SQL surface is Lakehouse SQL endpoint (some Warehouse features unavailable).
- Local mock must speak Delta/Parquet semantics.
