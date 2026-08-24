# ADR 0002 — Direct Lake semantic model

## Status

Accepted

## Context

Need low-latency certified reporting with hourly gold updates and a p95 page render < 3s.

## Decision

Author the semantic model in **TMDL**, bind to gold Delta via **Direct Lake**, with framing after successful gold gates only.

## Alternatives considered

1. **Import** — predictable but duplicates data and extends refresh window.
2. **DirectQuery to Warehouse** — freshness good; latency and capacity risk higher.
3. **Composite Import + DirectQuery** — complexity not justified at current volume.

## Consequences

- Model size coupled to gold column selection; hide technical columns.
- Aggregation tables may be added if p95 budget slips (documented in performance baseline).
- Refresh of model = framing; gated on gold quality pass.
