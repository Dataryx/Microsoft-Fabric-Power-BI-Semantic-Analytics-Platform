from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = ROOT / "quality" / "rules"
REQUIRED = {
    "rule_id",
    "table",
    "rule_type",
    "severity",
    "owner",
    "rationale",
    "runbook",
}


def validate_catalog(rules_dir: Path = RULES_DIR) -> list[str]:
    errors: list[str] = []
    if not rules_dir.exists():
        return errors
    for path in sorted(rules_dir.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rules = data.get("rules", [])
        if not isinstance(rules, list):
            errors.append(f"{path.name}: 'rules' must be a list")
            continue
        for i, rule in enumerate(rules):
            missing = REQUIRED - set(rule.keys())
            if missing:
                errors.append(f"{path.name}[{i}]: missing {sorted(missing)}")
            if rule.get("severity") not in {"blocking", "warning", "info", None}:
                errors.append(f"{path.name}[{i}]: invalid severity")
    return errors


def main() -> None:
    errors = validate_catalog()
    if errors:
        print("Catalog validation failed:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print("Quality catalog OK")


if __name__ == "__main__":
    main()
