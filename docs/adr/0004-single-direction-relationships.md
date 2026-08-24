# ADR 0004 — Single-direction relationships by default

## Status

Accepted

## Context

Bidirectional filters can create ambiguous paths and incorrect totals in star schemas.

## Decision

All relationships are **single-direction** (dimension → fact) unless an ADR amends a specific path. Many-to-many uses explicit bridge tables (`bridge_user_region`, `bridge_order_promotion`).

## Alternatives considered

1. Bidirectional dim↔fact for “easy” slicer propagation — rejected due to filter ambiguity.
2. Many-to-many without bridge — rejected.

## Consequences

- Field parameters and calculation groups must be authored with filter context discipline.
- RLS filter propagation uses `bridge_user_region` with appropriate cross-filter settings documented in the TMDL relationship file.
