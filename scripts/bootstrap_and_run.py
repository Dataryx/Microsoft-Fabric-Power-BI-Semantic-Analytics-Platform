#!/usr/bin/env python3
"""Single command: provision, generate data, run pipeline end-to-end."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", default="dev")
    parser.add_argument("--clean-data", action="store_true", default=True)
    parser.add_argument("--with-defects", action="store_true", help="Generate defective synthetic data")
    args = parser.parse_args()

    gen_cmd = [
        sys.executable,
        str(ROOT / "scripts" / "datagen" / "generate_synthetic.py"),
        "--out",
        str(ROOT / "datasets" / "synthetic"),
    ]
    if not args.with_defects:
        gen_cmd.append("--clean")
    subprocess.check_call(gen_cmd, cwd=ROOT)

    subprocess.check_call(
        [sys.executable, str(ROOT / "scripts" / "bootstrap_env.py"), "--env", args.env],
        cwd=ROOT,
        env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": f"{ROOT};{ROOT / 'src'}"},
    )

    from scripts.runtime.orchestrator import run_pipeline

    result = run_pipeline(args.env, full_reload=True)
    status = result.get("status") or (
        "succeeded" if all(s.get("status") == "succeeded" for s in result.get("steps", [])) else "failed"
    )
    print(status, result.get("run_id"))
    if status != "succeeded":
        sys.exit(1)


if __name__ == "__main__":
    main()
