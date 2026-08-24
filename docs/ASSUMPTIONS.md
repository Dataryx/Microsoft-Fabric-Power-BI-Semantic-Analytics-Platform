# Assumptions

Every ambiguous requirement is recorded here with reasoning and a revisit trigger.
Last reviewed: 2026-08-24.

| ID | Assumption | Reasoning | Revisit when |
| --- | --- | --- | --- |
| A001 | **Business domain** is retail sales and inventory (POS + ERP + CRM). | Placeholders were unset; retail exercises facts, SCDs, late arrivals, and PII cleanly. | Business stakeholders name a different domain. |
| A002 | **Top analytical questions:** (1) What are net sales and margin by region/store/product? (2) Where are stockouts and overstock risks? (3) How do promotions affect units and margin? (4) What is YoY / MoM sales trend? (5) Which stores underperform vs peer cohort? | Covers additive, semi-additive, time intelligence, and operational detail. | Product owner publishes a different question set. |
| A003 | **Sources:** POS order lines (CSV), ERP inventory snapshots (CSV), CRM customer master (CSV). No live connectors in this repo. | Sources unavailable; synthetic CSV keeps the contract identical to Fabric Copy activities. | Real connection strings / lakehouse landing zones are provided. |
| A004 | **Volume:** ~50k order lines/day steady state in synthetic data; design targets **10×** (~500k/day) with Delta partition by `order_date`. | Keeps local tests fast while exercising incremental watermarks. | Production volume telemetry exceeds 10× design. |
| A005 | **Refresh cadence:** hourly incremental (watermark on `updated_at_utc`); daily full rebuild of gold dims at 02:00 UTC. | Matches common retail SLA and the freshness SLO ≤ 2h. | Business requires near-real-time (<15 min). |
| A006 | **Personas:** executives (certified overview), regional managers (RLS-scoped ops), analysts (self-service exploration), platform engineers (quality + support). | Aligns with RLS region/role model and report suite. | Org chart or RACI changes. |
| A007 | **Privacy:** customer email/phone masked at silver; national_id tokenized; retention 400 days in bronze, 7 years aggregated gold. GDPR-style right-to-erasure runbook exists. | Conservative default for retail CRM. | Legal publishes a different retention schedule. |
| A008 | **RLS model:** region + role based via `dim_security_user` → `bridge_user_region`. OLS hides `Cost Amount` and `Margin Amount` from the `Store Associate` role. | Matches `<<RLS_MODEL>>` placeholder intent. | Security team defines finer grain (store-level). |
| A009 | **Alert channel:** Microsoft Teams webhook + email distribution list, both parameterized in config. | Common Fabric ops pattern; no live webhook required locally. | Ops names PagerDuty/ServiceNow as primary. |
| A010 | **Warning escalation:** same rule warning on **3** consecutive runs escalates to Sev3 ticket. | Balances noise vs signal. | Error-budget review changes threshold. |
| A011 | **Quarantine aging:** unresolved quarantine rows > **7 days** auto-open Sev3 ticket. | Enough time for source fix without silent backlog growth. | Quarantine volume SLO changes. |
| A012 | **Resolution-rate early warning:** alert at rolling rate **< 96%** (commitment is 95%). | Fail closed on support SLO before breach. | Support lead resets target. |
| A013 | **Problem threshold:** **3** occurrences of same `recurrence_key` in 30 days opens a problem record. | Industry-standard pattern clustering. | Reliability review adjusts. |
| A014 | **Performance budget:** p95 page render < 3s; no visual query > 5s on certified reports. | Matches stated NFR placeholder. | Capacity SKU or model complexity changes. |
| A015 | **Reliability SLO:** 99% of scheduled refreshes complete by 06:00 UTC; freshness lag < 2h during business hours (Mon–Fri 08:00–18:00 local store TZ mapped to UTC windows). | Matches NFR placeholders. | Business hours redefined. |
| A016 | **Local/mock Fabric runtime:** pipelines and notebooks run via a Python orchestrator (`scripts/runtime/`) that mirrors Fabric item interfaces. Live Fabric deploy is behind `FABRIC_MODE=live` and Key Vault refs. | No workspace credentials in this environment; interface parity preserves future cutover. | Service principal + workspace IDs are supplied. |
| A017 | **Storage engine locally:** DuckDB + Parquet/Delta-compatible layouts under `.local/lakehouse/` stand in for OneLake Lakehouse tables. | Reproducible offline; schema names `bronze`/`silver`/`gold` preserved. | Connected to a real Fabric lakehouse. |
| A018 | **Warehouse vs Lakehouse:** gold curated tables live in the **Lakehouse** (Delta) with Direct Lake semantic model; `scripts/database.sql` schemas remain the logical contract and are mirrored in DuckDB. | Direct Lake requires Lakehouse Delta; Warehouse SQL is used for control/quality/support metadata views where helpful. | Team mandates Warehouse-only gold. |
| A019 | **Ingestion tool:** metadata-driven **Spark/Python notebooks** (not Dataflows Gen2) for bronze landing, orchestrated by a pipeline definition. | Better idempotency, hashing, and testability as code. | Citizen-integrator Dataflows become mandatory. |
| A020 | **SCD strategy:** `dim_customer` and `dim_product` are **Type 2** on descriptive attrs; `dim_store` Type 1 on address, Type 2 on `region_code`/`store_type`; `dim_date` static seed. | Balances history needs vs churn. | Analytics requires store address history. |
| A021 | **Currency:** all facts stored in **USD** after silver FX conversion; calculation group allows display currency switch using daily rates. | Avoids double-counting across locales. | Multi-currency additive reporting required without conversion. |
| A022 | **Surrogate keys:** deterministic hash of natural key + `valid_from_utc` (for Type 2) truncated to signed bigint; unknown member = `-1`. | Idempotent re-runs; stable across environments. | Collision observed in production keys. |
| A023 | **Git identity for local commits:** platform uses local committer identity for checkpoint commits; remotes are never pushed per project instruction. | User forbade GitHub push; checkpoints still need commits. | Remote hosting policy changes. |
| A024 | **`scripts/database.sql`:** recreated as the canonical medallion schema bootstrap (repo was empty). Migrations under `scripts/migrations/` extend it. | Skeleton described in brief was missing from disk. | Original skeleton files are restored from backup. |
| A025 | **BPA:** Tabular Editor BPA rules checked in; CI runs a Python subset validator when Tabular Editor is absent. | TE may be unavailable in CI agents. | TE CLI installed on runners. |
| A026 | **Support ticket store:** SQLite/DuckDB table `support.ticket` locally; Fabric lakehouse table in live mode. Same schema file drives both. | Offline validation of 95% resolution KPI. | Connected to ServiceNow/Azure DevOps work items. |

## Transition note — `scripts/database.sql`

The repository was empty at kickoff. `scripts/database.sql` is created to match the intended skeleton (drop/recreate `DataWarehouse`, schemas `bronze`/`silver`/`gold`). Subsequent DDL lives in versioned migrations `scripts/migrations/V####__*.sql`. Bootstrap applies `database.sql` then migrations in order.
