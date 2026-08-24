from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


ROOT = Path(__file__).resolve().parents[2]


class PublishedSla(BaseModel):
    completeness_pct: float = 99.5
    freshness_hours: float = 2
    reconciliation_variance_pct: float = 0.1


class QualityConfig(BaseModel):
    warning_streak_escalation: int = 3
    quarantine_aging_days: int = 7
    circuit_breaker_threshold: int = 3
    published_sla: PublishedSla = Field(default_factory=PublishedSla)


class PathsConfig(BaseModel):
    local_root: str = ".local"
    lakehouse_root: str = ".local/lakehouse"
    duckdb_path: str = ".local/platform.duckdb"
    datasets: str = "datasets/synthetic"
    quality_artifacts: str = ".local/artifacts/quality"


class PlatformConfig(BaseModel):
    environment: str
    fabric_mode: str = "local"
    workspace: dict[str, Any] = Field(default_factory=dict)
    lakehouse: dict[str, Any] = Field(default_factory=dict)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    sources: dict[str, Any] = Field(default_factory=dict)
    refresh: dict[str, Any] = Field(default_factory=dict)
    quality: QualityConfig = Field(default_factory=QualityConfig)
    notifications: dict[str, Any] = Field(default_factory=dict)
    support: dict[str, Any] = Field(default_factory=dict)
    performance: dict[str, Any] = Field(default_factory=dict)
    security: dict[str, Any] = Field(default_factory=dict)
    git: dict[str, Any] = Field(default_factory=dict)

    def resolve_path(self, key: str) -> Path:
        raw = getattr(self.paths, key)
        p = Path(raw)
        return p if p.is_absolute() else ROOT / p


_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):

        def repl(m: re.Match[str]) -> str:
            return os.environ.get(m.group(1), "")

        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


def load_config(env: str | None = None) -> PlatformConfig:
    env_name = env or os.environ.get("SAP_ENV", "dev")
    path = ROOT / "config" / f"{env_name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return PlatformConfig.model_validate(_expand_env(raw))


def load_source_registry(config: PlatformConfig | None = None) -> list[dict[str, Any]]:
    cfg = config or load_config()
    reg_path = ROOT / cfg.sources.get("registry", "config/source_registry.yaml")
    data = yaml.safe_load(reg_path.read_text(encoding="utf-8"))
    return list(data.get("sources", []))
