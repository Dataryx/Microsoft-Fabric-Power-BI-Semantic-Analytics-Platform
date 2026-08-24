from __future__ import annotations

import argparse
from pathlib import Path

from sap.config import ROOT, load_config
from sap.lakehouse import Lakehouse


def deploy(env: str) -> None:
    cfg = load_config(env)
    mode = cfg.fabric_mode
    print(f"Deploy env={env} mode={mode}")
    if mode == "local":
        from scripts.bootstrap_env import bootstrap

        lh = bootstrap(env)
        print(f"Local deploy OK: {lh.db_path}")
        lh.close()
        return
    # Live Fabric: interface placeholder — requires SP + workspace (A016).
    raise SystemExit(
        "Live Fabric deploy requires FABRIC_MODE=live credentials. "
        "See docs/ASSUMPTIONS.md A016. Use fabric_mode=local for offline deploy."
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", default="dev")
    args = parser.parse_args()
    deploy(args.env)


if __name__ == "__main__":
    main()
