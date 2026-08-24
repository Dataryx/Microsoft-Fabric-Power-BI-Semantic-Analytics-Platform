# Semantic Analytics Platform — Architecture Overview

## Purpose

Governed medallion lakehouse on Microsoft Fabric feeding a curated Direct Lake Power BI semantic model and reporting layer, with automated data-quality gates, version-controlled deployment, and structured support operations.

## Principle

Optimize for correctness, reproducibility, and operability. The platform must **refuse to publish bad data** rather than publish with warnings.

## Logical architecture

```mermaid
flowchart TB
  subgraph sources [Source Systems]
    POS[POS CSV Exports]
    ERP[ERP Inventory CSV]
    CRM[CRM Customer CSV]
  end

  subgraph bronze [Bronze Lakehouse]
    B1[Append-only Delta]
    META[Ingestion metadata columns]
    CTRL[Control tables]
  end

  subgraph gates [Quality Gates - fail closed]
    G1[source to bronze]
    G2[bronze to silver]
    G3[silver to gold]
    G4[gold to semantic refresh]
    G5[pre-release CI]
  end

  subgraph silver [Silver Lakehouse]
    S1[Conformed entities]
    SCD[SCD1 / SCD2]
    PII[PII masked]
  end

  subgraph gold [Gold Lakehouse]
    DIM[dim_*]
    FACT[fact_*]
    BRIDGE[bridge_*]
  end

  subgraph semantic [Semantic Layer]
    SM[Direct Lake TMDL model]
    RLS[RLS / OLS]
  end

  subgraph reports [Reporting]
    R1[Executive]
    R2[Operational]
    R3[Self-service]
    R4[Data Quality]
    R5[Support Ops]
  end

  subgraph ops [Platform Ops]
    Q[quality_results]
    L[structured logs]
    T[support tickets]
  end

  POS --> G1 --> B1
  ERP --> G1
  CRM --> G1
  B1 --> META
  B1 --> G2 --> S1
  S1 --> SCD
  S1 --> PII
  S1 --> G3 --> DIM
  G3 --> FACT
  G3 --> BRIDGE
  DIM --> G4 --> SM
  FACT --> G4
  SM --> RLS
  SM --> R1 & R2 & R3 & R4 & R5
  G2 & G3 & G4 --> Q
  G1 & G2 & G3 & G4 --> L
  G2 & G3 & G4 -.->|blocking failure| T
```

## Physical mapping

| Concern | Fabric (live) | Local mock (`FABRIC_MODE=local`) |
| --- | --- | --- |
| Object storage | OneLake Lakehouse Delta | `.local/lakehouse/{bronze,silver,gold}/*.parquet` |
| SQL endpoint | Lakehouse SQL / Warehouse | DuckDB database `.local/platform.duckdb` |
| Orchestration | Data Factory pipelines | `scripts/runtime/orchestrator.py` |
| Notebooks | Fabric Spark notebooks | Same `.py` modules under `fabric/notebooks/` |
| Secrets | Key Vault / Fabric connections | `.env` / env vars (never committed) |
| Semantic model | Direct Lake on gold | TMDL validated; DAX tests on DuckDB fixtures |

## Layer contracts

### Bronze

- Append-only raw payloads plus `_source_system`, `_source_file`, `_ingested_at_utc`, `_batch_id`, `_row_hash`.
- No business transforms.
- Watermark-driven incremental loads; full reload is an explicit parameter.

### Silver

- Deduplicated on business keys; standardized types/units; PII masked.
- Declared per-table contracts in `quality/rules/`.
- SCD tracking with `valid_from_utc`, `valid_to_utc`, `is_current`.

### Gold

- Dimensional star schema: `dim_*`, `fact_*`, `bridge_*`.
- Surrogate keys; unknown member `-1` on every dimension.
- Grain and measure additivity documented in `docs/architecture/dimensional-model.md`.

### Semantic

- Direct Lake TMDL in `semantic-model/`.
- Single-direction relationships by default.
- Calculation groups for time intelligence and display currency.
- Field parameters for self-service.
- RLS (region/role) + OLS (restricted measures).

## Environment topology

```
feature/*  →  PR CI gates
main       →  deploy dev  →  test (deployment pipeline)  →  prod
```

Config: `config/dev.yaml`, `config/test.yaml`, `config/prod.yaml` — no secrets.

## Fail-closed promotion

Every layer boundary uses staging + atomic swap. Blocking quality failures:

1. Write `quality_results` and quarantine rows.
2. Abort promotion; leave target at last known-good.
3. Emit metric + notification.
4. Auto-create support ticket (workstream 9).
5. Do **not** trigger semantic-model refresh.

## Related docs

- [Dimensional model](dimensional-model.md)
- [ADRs](../adr/)
- [Access model](../governance/access-model.md)
- [Assumptions](../ASSUMPTIONS.md)
