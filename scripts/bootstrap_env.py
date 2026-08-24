from __future__ import annotations

import argparse
from pathlib import Path

from sap.config import ROOT, load_config
from sap.lakehouse import Lakehouse


MIGRATIONS_DIR = ROOT / "scripts" / "migrations"


def apply_sql_file(lh: Lakehouse, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    # DuckDB executes statement-by-statement; split on semicolons carefully.
    for stmt in _split_sql(sql):
        if stmt.strip():
            lh.execute(stmt)


def _split_sql(sql: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    for line in sql.splitlines():
        if line.strip().startswith("--"):
            continue
        buf.append(line)
        if ";" in line:
            chunk = "\n".join(buf)
            parts.extend(p.strip() for p in chunk.split(";") if p.strip())
            buf = []
    if buf:
        tail = "\n".join(buf).strip()
        if tail:
            parts.append(tail)
    return parts


def bootstrap(env: str = "dev") -> Lakehouse:
    config = load_config(env)
    lh = Lakehouse(config)
    # Base schemas from database.sql
    apply_sql_file(lh, ROOT / "scripts" / "database.sql")
    # Fix: database.sql drops DB which DuckDB may not support the same way —
    # ensure schemas exist explicitly.
    for schema in [
        "bronze",
        "silver",
        "gold",
        "ctl",
        "qa",
        "support",
        "ops",
        "bronze_quarantine",
        "silver_quarantine",
        "gold_quarantine",
        "stg",
    ]:
        lh.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    migrations = sorted(MIGRATIONS_DIR.glob("V*.sql"))
    lh.execute(
        """
        CREATE TABLE IF NOT EXISTS ctl.schema_migrations (
          version VARCHAR PRIMARY KEY,
          applied_at_utc TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    applied = {
        r[0]
        for r in lh.execute("SELECT version FROM ctl.schema_migrations").fetchall()
    }
    for path in migrations:
        version = path.name
        if version in applied:
            continue
        # V0002 creates quarantine schema after using it in first draft — apply schemas first
        apply_sql_file(lh, path)
        lh.execute(
            "INSERT INTO ctl.schema_migrations (version) VALUES (?)",
            [version],
        )
    # local dirs
    for key in ("local_root", "lakehouse_root", "quality_artifacts"):
        config.resolve_path(key).mkdir(parents=True, exist_ok=True)
    (config.resolve_path("datasets")).mkdir(parents=True, exist_ok=True)
    return lh


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap local Fabric mock environment")
    parser.add_argument("--env", default="dev")
    args = parser.parse_args()
    lh = bootstrap(args.env)
    print(f"Bootstrapped env={args.env} db={lh.db_path}")
    lh.close()


if __name__ == "__main__":
    main()
