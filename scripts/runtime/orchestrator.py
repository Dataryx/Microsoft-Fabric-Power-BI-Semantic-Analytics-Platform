from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

from fabric.notebooks.nb_bronze_ingest import run_bronze
from fabric.notebooks.nb_silver_conform import run_silver
from sap.config import ROOT, load_config
from sap.lakehouse import Lakehouse
from sap.logging_ops import RunContext
from sap.notify import Notifier
from scripts.bootstrap_env import bootstrap


def _retry(fn, attempts: int = 3, base: float = 0.5, jitter: float = 0.2):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last = exc
            sleep = base * (2**i) + random.uniform(0, jitter)
            time.sleep(sleep)
    raise last  # type: ignore[misc]


def run_pipeline(env: str = "dev", full_reload: bool = True, stop_after: str | None = None) -> dict:
    cfg = load_config(env)
    lh = bootstrap(env)
    ctx = RunContext(lh, trigger="pipeline")
    ctx.start()
    notifier = Notifier(lh, cfg.notifications)
    outcome = {"run_id": ctx.run_id, "steps": []}

    def bronze():
        return run_bronze(lh, full_reload=full_reload, ctx=ctx)

    try:
        _retry(bronze)
        outcome["steps"].append({"name": "bronze", "status": "succeeded"})
        if stop_after == "bronze":
            ctx.finish("succeeded")
            return outcome

        # Gate placeholder until quality engine wired — always pass structure here;
        # Phase 4 replaces with real gates.
        from quality.gates.runner import run_gate

        g1 = run_gate(lh, ctx, "bronze_to_silver")
        outcome["steps"].append({"name": "gate_bronze_silver", "status": g1["status"], **g1})
        if g1["status"] == "failed":
            notifier.emit(
                "Sev2",
                "Bronze→Silver gate blocked",
                f"Run {ctx.run_id} blocked",
                "RB-GATE-001",
                {"run_id": ctx.run_id, "gate": g1},
            )
            ctx.finish("failed")
            return outcome

        run_silver(lh, ctx)
        outcome["steps"].append({"name": "silver", "status": "succeeded"})
        if stop_after == "silver":
            ctx.finish("succeeded")
            return outcome

        g2 = run_gate(lh, ctx, "silver_to_gold")
        outcome["steps"].append({"name": "gate_silver_gold", "status": g2["status"], **g2})
        if g2["status"] == "failed":
            notifier.emit(
                "Sev2",
                "Silver→Gold gate blocked",
                f"Run {ctx.run_id} blocked",
                "RB-GATE-002",
                {"run_id": ctx.run_id, "gate": g2},
            )
            ctx.finish("failed")
            return outcome

        from fabric.notebooks.nb_gold_curate import run_gold

        run_gold(lh, ctx)
        outcome["steps"].append({"name": "gold", "status": "succeeded"})

        g3 = run_gate(lh, ctx, "gold_to_semantic")
        outcome["steps"].append({"name": "gate_gold_semantic", "status": g3["status"], **g3})
        if g3["status"] == "failed":
            notifier.emit(
                "Sev1",
                "Gold→Semantic gate blocked",
                f"Run {ctx.run_id} blocked; known-good retained",
                "RB-GATE-003",
                {"run_id": ctx.run_id, "gate": g3},
            )
            ctx.finish("failed")
            return outcome

        from fabric.notebooks.nb_semantic_frame import run_semantic_frame

        run_semantic_frame(lh, ctx)
        outcome["steps"].append({"name": "semantic", "status": "succeeded"})
        ctx.finish("succeeded")
        outcome["status"] = "succeeded"
    except Exception as exc:  # noqa: BLE001
        ctx.log("ERROR", "PIPELINE_FAIL", str(exc))
        notifier.emit("Sev2", "Pipeline failed", str(exc), "RB-PIPE-001", {"run_id": ctx.run_id})
        ctx.finish("failed")
        outcome["status"] = "failed"
        outcome["error"] = str(exc)
        raise
    finally:
        art = cfg.resolve_path("quality_artifacts")
        art.mkdir(parents=True, exist_ok=True)
        (art / f"pipeline_{ctx.run_id}.json").write_text(json.dumps(outcome, default=str, indent=2))
        lh.close()
    return outcome


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", default="dev")
    parser.add_argument("--full-reload", action="store_true", default=True)
    parser.add_argument("--stop-after", choices=["bronze", "silver", "gold"], default=None)
    args = parser.parse_args()
    result = run_pipeline(args.env, full_reload=args.full_reload, stop_after=args.stop_after)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
