# ADR 0003 — Notebooks for ingestion/transform vs Dataflows Gen2

## Status

Accepted

## Context

Bronze landing and silver conformance must be idempotent, unit-testable, and metadata-driven.

## Decision

Use **Python/Spark notebooks** (and shared `src/platform` library) for bronze→silver→gold. Pipelines orchestrate notebooks. Dataflows Gen2 are out of scope for critical path.

## Alternatives considered

1. **Dataflows Gen2** — faster for citizen prep; weaker as-code testing and SCD/hash control.
2. **Pure T-SQL stored procs** — good for Warehouse; weaker for nested JSON/CSV edge cases and local mock parity.

## Consequences

- Higher engineering bar; better CI coverage.
- Source onboarding = registry row + contract + rule file, not new pipeline graphs.
