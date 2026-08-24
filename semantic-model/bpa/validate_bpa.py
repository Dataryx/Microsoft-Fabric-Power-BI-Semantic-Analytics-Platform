from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MEASURES = ROOT / "dax" / "measures.yaml"
TMDL_MEASURES = ROOT / "RetailSales.SemanticModel" / "definition" / "tables" / "Sales.measures.tmdl"
RULES = ROOT / "bpa" / "rules.json"


def validate() -> list[str]:
    errors: list[str] = []
    measures = yaml.safe_load(MEASURES.read_text(encoding="utf-8"))["measures"]
    tmdl = TMDL_MEASURES.read_text(encoding="utf-8") if TMDL_MEASURES.exists() else ""

    for m in measures:
        if not m.get("description"):
            errors.append(f"{m['name']}: missing description")
        if not m.get("format"):
            errors.append(f"{m['name']}: missing format")
        dax = m.get("dax", "")
        if "/" in dax and "DIVIDE" not in dax:
            # allow comments only
            if re.search(r"(?<!DIVIDE\s)\s/\s", dax):
                errors.append(f"{m['name']}: use DIVIDE instead of /")
        if m["name"] not in tmdl and m.get("table") == "Sales":
            errors.append(f"{m['name']}: not found in Sales.measures.tmdl")

    if "discourageImplicitMeasures" not in (ROOT / "RetailSales.SemanticModel" / "definition" / "model.tmdl").read_text(
        encoding="utf-8"
    ):
        errors.append("model.tmdl must set discourageImplicitMeasures")
    return errors


def main() -> None:
    errs = validate()
    if errs:
        print("BPA validation failed:")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    print("BPA validation OK")


if __name__ == "__main__":
    main()
