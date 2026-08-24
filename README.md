# Semantic Analytics Platform

Governed medallion lakehouse (bronze → silver → gold) on Microsoft Fabric, feeding a Direct Lake Power BI semantic model, with fail-closed data-quality gates, CI/CD, and production support operations.

## Quickstart (local mock)

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
# Unix:    source .venv/bin/activate
pip install -r requirements.txt
make setup
make test
make run-e2e
```

Single command from a clean state (after Python 3.11+ is available):

```bash
python scripts/bootstrap_and_run.py
```

This provisions the local DuckDB lakehouse, generates synthetic data, runs bronze→silver→gold with quality gates, refreshes the semantic fixture, and validates support intake.

## Architecture

See [docs/architecture/overview.md](docs/architecture/overview.md).

```text
sources (CSV) → bronze → [gate] → silver → [gate] → gold → [gate] → Direct Lake model → reports
                                      ↘ quarantine / quality_results / support tickets
```

## Repository map

| Path | Role |
| --- | --- |
| `config/` | Per-environment YAML (no secrets) |
| `datasets/` | Synthetic retail data + fixtures |
| `fabric/` | Pipelines, notebooks, lakehouse DDL |
| `semantic-model/` | TMDL + BPA rules |
| `reports/` | PBIP report definitions |
| `quality/` | Rule catalog, engine, gates |
| `support/` | Incident model, automation, seed data |
| `scripts/` | Bootstrap, migrations, runtime, datagen |
| `src/sap/` | Shared Python library (Semantic Analytics Platform) |
| `tests/` | Unit, contract, quality, DAX, integration |
| `docs/` | Architecture, ADRs, runbooks, support |

## Task runner

| Target | Purpose |
| --- | --- |
| `make setup` | Install deps, create local dirs, apply DDL |
| `make lint` | Ruff + format check |
| `make test` | Fast PR suite |
| `make quality` | Rule catalog + gate fixtures |
| `make deploy` | Deploy to configured env (local or live) |
| `make run-e2e` | Full local pipeline |

## Environments

`dev` → `test` → `prod`. Parameters in `config/{env}.yaml`. Secrets via env / Key Vault references only.

## Support

Open a ticket via the request form template in `docs/support/templates/intake.md`, or rely on automated intake from blocking gate failures. Runbooks: `docs/runbooks/`.

## Transition from skeleton `database.sql`

`scripts/database.sql` remains the medallion schema bootstrap. Additive objects live in `scripts/migrations/`. See `docs/ASSUMPTIONS.md` (A024).

## License

Internal use — Indominus / project stakeholders.
