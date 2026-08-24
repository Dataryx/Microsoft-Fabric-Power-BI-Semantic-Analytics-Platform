from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import duckdb
import structlog

from sap.config import PlatformConfig, ROOT, load_config

logger = structlog.get_logger()


def utc_now() -> datetime:
    return datetime.now(UTC)


def new_run_id() -> str:
    return str(uuid4())


def git_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return os.environ.get("GIT_SHA", "unknown")


def row_hash(payload: dict[str, Any], exclude: set[str] | None = None) -> str:
    skip = exclude or set()
    items = {k: v for k, v in payload.items() if k not in skip}
    blob = json.dumps(items, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def deterministic_surrogate_key(*parts: Any) -> int:
    """Signed 63-bit key from natural key parts. Unknown member is -1 (caller)."""
    material = "|".join("" if p is None else str(p) for p in parts)
    digest = hashlib.blake2b(material.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "big", signed=False) & ((1 << 63) - 1)
    return value if value != 0 else 1


def mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    return f"{local[:1]}***@{domain}"


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = "".join(c for c in phone if c.isdigit())
    if len(digits) < 4:
        return "***"
    return f"***-***-{digits[-4:]}"


def tokenize_pii(value: str | None, secret: str | None = None) -> str | None:
    if value is None or value == "":
        return None
    key = (secret or os.environ.get("PII_HMAC_SECRET", "local-dev-only")).encode()
    return hashlib.blake2b(value.encode("utf-8"), key=key, digest_size=16).hexdigest()


class Lakehouse:
    """Local DuckDB-backed lakehouse mirroring Fabric schemas."""

    def __init__(self, config: PlatformConfig | None = None):
        self.config = config or load_config()
        self.db_path = self.config.resolve_path("duckdb_path")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lakehouse_root = self.config.resolve_path("lakehouse_root")
        self.lakehouse_root.mkdir(parents=True, exist_ok=True)
        self._conn: duckdb.DuckDBPyConnection | None = None

    @property
    def conn(self) -> duckdb.DuckDBPyConnection:
        if self._conn is None:
            self._conn = duckdb.connect(str(self.db_path))
        return self._conn

    def execute(self, sql: str, params: list[Any] | None = None):
        if params:
            return self.conn.execute(sql, params)
        return self.conn.execute(sql)

    def executemany(self, sql: str, params: list[list[Any]]):
        return self.conn.executemany(sql, params)

    def table_exists(self, schema: str, table: str) -> bool:
        row = self.conn.execute(
            """
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = ? AND table_name = ?
            """,
            [schema, table],
        ).fetchone()
        return row is not None

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def parquet_path(self, schema: str, table: str) -> Path:
        path = self.lakehouse_root / schema / f"{table}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def write_df(self, schema: str, table: str, df, mode: str = "overwrite") -> int:
        """Write pandas DataFrame to schema.table and optional parquet snapshot."""
        full = f"{schema}.{table}"
        self.conn.register("_tmp_df", df)
        if mode == "overwrite":
            self.conn.execute(f"CREATE OR REPLACE TABLE {full} AS SELECT * FROM _tmp_df")
        elif mode == "append":
            if not self.table_exists(schema, table):
                self.conn.execute(f"CREATE TABLE {full} AS SELECT * FROM _tmp_df")
            else:
                self.conn.execute(f"INSERT INTO {full} SELECT * FROM _tmp_df")
        else:
            raise ValueError(f"Unknown mode: {mode}")
        self.conn.unregister("_tmp_df")
        pq = self.parquet_path(schema, table)
        self.conn.execute(f"COPY {full} TO '{pq.as_posix()}' (FORMAT PARQUET)")
        return len(df)

    def atomic_swap(self, schema: str, staging: str, target: str) -> None:
        """Replace target with staging contents atomically within a transaction."""
        self.conn.execute("BEGIN TRANSACTION")
        try:
            self.conn.execute(
                f"CREATE OR REPLACE TABLE {schema}.{target} AS SELECT * FROM {schema}.{staging}"
            )
            self.conn.execute(f"DROP TABLE IF EXISTS {schema}.{staging}")
            self.conn.execute("COMMIT")
            pq = self.parquet_path(schema, target)
            self.conn.execute(
                f"COPY {schema}.{target} TO '{pq.as_posix()}' (FORMAT PARQUET)"
            )
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
