"""`make demo-data` (T-17, R-009): build the whole demo state in one command.

  1. network   GIS view -> data/lake/gold/network   (DATA_MODE: overlay | sample | fixture; D-28)
  2. scenario  seeded mutations of the GIS -> truth network + ground truth (p4)  data/lake/scenarios/<seed>/
  3. evidence  synthetic observations from the truth (p4) -> bronze files + Postgres via gridtrust.lake (p2)
  4. engine    match -> discrepancies -> trust -> snapshot (p2), if gridtrust.engine.run_all exists yet

The GIS the app serves is step 1 (what PPC has); the truth only feeds the evidence generators and
`make eval`. Every stage prints one line; a missing optional stage is reported, never faked.
"""

from __future__ import annotations

import argparse
import importlib
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LAKE = REPO / "data" / "lake"
GOLD = LAKE / "gold" / "network"
SAMPLE = REPO / "data" / "raw" / "ppc_sample" / "Retea_JT_PTAB_7812.kmz"


def _say(stage: str, msg: str) -> None:
    print(f"[demo-data] {stage:<9} {msg}", flush=True)


def _mode() -> str:
    m = os.environ.get("DATA_MODE", "").strip().lower()
    if m in ("overlay", "sample", "fixture"):
        return m
    return "overlay" if SAMPLE.exists() else "fixture"


def _reset_server_db() -> bool:
    """Fresh demo state via gridtrust.db.reset_demo() once p2 adds it (db.reset refuses the server DB)."""
    db = importlib.import_module("gridtrust.db")
    fn = getattr(db, "reset_demo", None)
    if fn is None:
        return False
    fn()
    _say("lake", "server database reset for a fresh demo state")
    return True


def build(seed: int = 42, mode: str | None = None, skip_db: bool = False) -> dict:
    t0 = time.time()
    summary: dict = {"seed": seed}

    # 1. network (the GIS view)
    from gridtrust.ingest.build import build_network, counts

    mode = mode or _mode()
    build_network(mode, SAMPLE, out_dir=GOLD)
    summary["network"] = counts(GOLD) if callable(counts) else str(GOLD)
    _say("network", f"mode={mode} -> {GOLD.relative_to(REPO)}")

    # 2. scenario (truth with injected changes)
    from gridtrust.scenarios.mutations import ScenarioFactory

    scen_dir = LAKE / "scenarios" / str(seed)
    truth = ScenarioFactory(seed=seed).apply_mutations(GOLD, scen_dir)
    summary["mutations"] = len(truth)
    _say("scenario", f"{len(truth)} injected changes -> {scen_dir.relative_to(REPO)}")

    # 3. evidence from the truth
    from gridtrust.sources.generators.pipeline import run_evidence_pipeline

    obs = run_evidence_pipeline(scen_dir / "truth_network", truth, LAKE / "bronze", seed=seed)
    summary["observations"] = len(obs)
    _say("evidence", f"{len(obs)} synthetic observations generated")
    if skip_db:
        _say("lake", "skipped (--no-db)")
        return summary

    from gridtrust.contracts.evidence import Observation
    from gridtrust.lake import add_observations, get_observations

    fresh = _reset_server_db()
    existing = len(get_observations())
    if existing and not fresh:
        _say("lake", f"{existing} observations already stored: skipped to avoid duplicates (no reset yet)")
    else:
        res = add_observations([Observation.model_validate(o.model_dump()) for o in obs])
        summary["stored"] = len(res.get("ids", []))
        _say("lake", f"{summary['stored']} observations stored in Postgres")

    # 4. engine (p2): optional until it lands
    try:
        engine = importlib.import_module("gridtrust.engine")
        run_all = engine.run_all
    except (ImportError, AttributeError):
        _say("engine", "not available yet (gridtrust.engine.run_all): trust stays on the fake provider")
    else:
        summary["engine"] = run_all(database=None)
        _say("engine", f"done: {summary['engine']}")

    _say("done", f"in {time.time() - t0:.1f}s")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the demo state (make demo-data).")
    ap.add_argument("--seed", type=int, default=int(os.environ.get("DEMO_SEED", "42")))
    ap.add_argument("--mode", choices=["overlay", "sample", "fixture"], default=None)
    ap.add_argument("--no-db", action="store_true", help="stop before writing to Postgres")
    a = ap.parse_args()
    try:
        build(a.seed, a.mode, a.no_db)
    except Exception as exc:  # one clear line for the presenter, full trace for the developer
        _say("FAILED", f"{type(exc).__name__}: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    sys.exit(main())
