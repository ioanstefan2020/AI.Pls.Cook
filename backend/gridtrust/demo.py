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
import math
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pyproj import Transformer

from gridtrust.contracts.evidence import Observation, RawRef
from gridtrust.contracts.network import NetworkModel, load_network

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

    from gridtrust.lake import add_observations, get_observations

    fresh = _reset_server_db()
    existing = len(get_observations())
    if existing and not fresh:
        _say("lake", f"{existing} observations already stored: skipped to avoid duplicates (no reset yet)")
    else:
        res = add_observations([Observation.model_validate(o.model_dump()) for o in obs])
        summary["stored"] = len(res.get("ids", []))
        _say("lake", f"{summary['stored']} observations stored in Postgres")
        layer = demo_observations(load_network(str(GOLD)))
        if layer:
            add_observations(layer)
            summary["demo_layer"] = summarize(layer)
            _say("script", f"demo script layer: {summary['demo_layer']}")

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


def build_real(skip_db: bool = False) -> dict:
    """Build the real-imagery demo state from cache (T-54, R-p1-013)."""
    t0 = time.time()
    summary: dict = {"mode": "real"}

    # 1. Real legacy GIS network
    legacy_geojson = REPO / "data" / "fixtures" / "real_demo" / "legacy.geojson"
    if not legacy_geojson.exists():
        _say("legacy", "generating legacy GIS from fixtures...")
        from gridtrust.scenarios.legacy_maker import build_legacy_scenario

        build_legacy_scenario()

    from gridtrust.gisio.datasets import activate, add_dataset, load_registry

    # Reuse the demo legacy dataset on reruns instead of registering a new copy each time.
    prev = next(
        (
            it
            for it in load_registry()["items"]
            if it["name"] == "PPC PTAB 7812 Legacy" and it["role"] == "legacy"
        ),
        None,
    )
    ds_res = prev or add_dataset(
        "legacy.geojson", legacy_geojson.read_bytes(), "PPC PTAB 7812 Legacy", "legacy"
    )
    ds_id = ds_res["dataset_id"]
    nodes_cnt = ds_res["n_nodes"]
    edges_cnt = ds_res["n_edges"]
    _say("network", f"registered legacy dataset {ds_id} ({nodes_cnt} nodes, {edges_cnt} edges)")

    # 2. Triangulate detections from cached bronze/fixtures if needed
    from gridtrust.detection.triangulate import main as run_triangulate

    out_detected = LAKE / "gold" / "detected_assets.geojson"
    if not out_detected.exists():
        run_triangulate([])
    _say("detection", f"detected assets ready at {out_detected.relative_to(REPO)}")

    # 3. Reset DB and ingest real observations
    if not skip_db:
        _reset_server_db()
        from gridtrust.contracts.evidence import Observation, RawRef
        from gridtrust.engine.imagery import sync_imagery_observations
        from gridtrust.lake import add_observations
        from gridtrust.network import store

        net = store.get_network()
        n_obs = sync_imagery_observations(network=net)
        _say("lake", f"stored {n_obs} real imagery observations in Postgres")

        # Telemetry from smart meter detecting an unmapped active consumer on feeder line PTAB 7812
        now_iso = datetime.now(UTC).isoformat()
        sm_obs = [
            Observation(
                source_id="smart_meter",
                lineage_id="SM-RO-7812-089",
                observed_at=now_iso,
                target_asset_id="N-P-0010",
                claim="attribute",
                value={"attribute": "smart_meter_load", "value": "4.2_kW_active_unmapped"},
                extractor_confidence=0.95,
                raw_ref=RawRef(
                    uri="meters://SM-RO-7812-089",
                    snippet=(
                        "Smart meter SM-RO-7812-089 (POD RO0018274192) telemetry "
                        "reports active power load (4.2 kW) on pole N-P-0010 feeder line PTAB 7812. "
                        "No changes detected in street-level imagery; new consumer is unmapped in GIS."
                    ),
                ),
            ),
            Observation(
                source_id="smart_meter",
                lineage_id="SM-RO-7812-089",
                observed_at=now_iso,
                target_asset_id=None,
                claim="exists",
                geom={"type": "Point", "coordinates": [26.0599405, 44.2856081]},
                value={
                    "kind": "consumer",
                    "code": "C-UNMAPPED-7812-089",
                    "pod": "RO0018274192",
                    "active_kw": 4.2,
                },
                extractor_confidence=0.92,
                raw_ref=RawRef(
                    uri="meters://SM-RO-7812-089",
                    snippet=(
                        "Smart meter SM-RO-7812-089 reports active power load on feeder line PTAB 7812, "
                        "but consumer is missing from GIS."
                    ),
                ),
            ),
        ]
        add_observations(sm_obs)
        _say("lake", "stored smart meter unmapped consumer telemetry observations in Postgres")

    # 4. Activate dataset & run engine in real mode
    os.environ["DATA_MODE"] = "real"
    act_res = activate(ds_id)
    _say("activate", f"activated {ds_id}: open_discrepancies={act_res.get('open_discrepancies')}")

    from gridtrust.engine import run_all

    engine_res = run_all(database=None)
    summary["engine"] = engine_res
    _say("engine", f"done: {summary['engine']}")

    _say("done", f"real demo state ready in {time.time() - t0:.1f}s")
    return summary


# --- demo script layer -----------------------------------------------------------------------------
# Demo script layer (T-17): a few hand-placed SYNTHETIC observations so the 60-second script has its cases.
#
# Added by `make demo-data` after p4's generated evidence. Every observation is synthetic (its source is
# flagged synthetic in config/sources.yaml) and carries provenance. The cases (docs/DEMO.md):
#   A. E-0451: work order WO-2291 + connection file say the LES cable was moved 14.2 m (roundabout).
#   B. Five FALSE Mapillary "new pole" detections in an empty spot: a reviewer batch-rejects them.
#   C. Fresh field checks agreeing with the GIS across one zone, so it shows green.
#   D. Several recent field and citizen reports contradicting assets in the demo zone, so it shows red.
# Only fixture-town ids are used; on a network without them the layer adds nothing.

DEMO_ZONE = "Z-N-PT-0012"  # red zone with E-0451
GREEN_ZONE = "Z-N-PT-0014"
RED_ZONE_MOVES = 12  # roundabout works (WO-2291 area): field survey finds LV routes moved
_TO_M = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
_TO_DEG = Transformer.from_crs("EPSG:3844", "EPSG:4326", always_xy=True)


def _shift_line(coords: list[list[float]], offset_m: float) -> list[list[float]]:
    """Keep both ends, push the interior to the right of travel by offset_m (a rerouted cable)."""
    pts = [_TO_M.transform(c[0], c[1]) for c in coords]
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1.0
    nx, ny = dy / n, -dx / n
    mids = pts[1:-1] or [((x0 + x1) / 2, (y0 + y1) / 2)]
    moved = [(x + nx * offset_m, y + ny * offset_m) for x, y in mids]
    out = [pts[0], *moved, pts[-1]]
    return [[round(v, 7) for v in _TO_DEG.transform(x, y)] for x, y in out]


def _offset_point(lon: float, lat: float, dx: float, dy: float) -> list[float]:
    x, y = _TO_M.transform(lon, lat)
    return [round(v, 7) for v in _TO_DEG.transform(x + dx, y + dy)]


def _ref(uri: str, snippet: str, page: int | None = 1, photo: str | None = None) -> RawRef:
    return RawRef(uri=uri, page=page, snippet=snippet, photo=photo)


def demo_observations(model: NetworkModel) -> list[Observation]:
    obs: list[Observation] = []
    e451 = model.get("E-0451")
    if e451 is None:
        return obs

    # A. the scripted move
    route = _shift_line(e451.geom["coordinates"], 14.2)
    line = {"type": "LineString", "coordinates": route}
    obs.append(
        Observation(
            source_id="work_order",
            lineage_id="WO-2291",
            observed_at="2026-10-25T10:00:00+03:00",
            target_asset_id="E-0451",
            geom=line,
            claim="position",
            value={"route": "proposed", "offset_m": 14.2},
            extractor_confidence=0.86,
            position_sigma_m=3.0,
            raw_ref=_ref(
                "data/fixtures/mini/docs/WO-2291.txt",
                "cablu LES mutat pe partea dreapta a sensului giratoriu, traseu modificat cu 14.2 metri",
            ),
        )
    )
    obs.append(
        Observation(
            source_id="atr",
            lineage_id="PRJ-1044",
            observed_at="2026-09-02T09:00:00+03:00",
            target_asset_id="E-0451",
            geom=line,
            claim="position",
            value={"route": "proposed", "offset_m": 14.2},
            extractor_confidence=0.9,
            position_sigma_m=3.0,
            raw_ref=_ref(
                "data/fixtures/mini/docs/ATR-1044.txt", "traseu racord pe partea dreapta a sensului giratoriu"
            ),
        )
    )

    # B. false Mapillary poles in an empty spot ~60-90 m off the network of zone 0013
    pt13 = model.get("N-PT-0013")
    if pt13 is not None:
        lon, lat = pt13.geom["coordinates"][:2]
        for i in range(5):
            obs.append(
                Observation(
                    source_id="mapillary",
                    lineage_id=f"MLY-DET-{i + 1:03d}",
                    observed_at=f"2026-11-0{i + 1}T12:00:00+02:00",
                    geom={"type": "Point", "coordinates": _offset_point(lon, lat, -70 - 9 * i, 60 + 7 * i)},
                    claim="exists",
                    value={"kind": "pole", "object_value": "object--support--utility-pole"},
                    extractor_confidence=0.55,
                    raw_ref=_ref(
                        f"mapillary://map_features/demo-{i + 1}", "utility pole detected (synthetic)", None
                    ),
                )
            )

    # C. a fresh field survey of the green zone confirms each asset: exists, position, attribute, parent
    def check(a, claim: str, value: dict[str, Any], text: str) -> Observation:
        return Observation(
            source_id="field_crew",
            lineage_id=f"FC-1110-{a.id}",
            observed_at="2026-11-10T11:00:00+02:00",
            target_asset_id=a.id,
            geom=a.geom,
            claim=claim,
            value=value,
            position_sigma_m=2.0 if claim == "position" else None,
            raw_ref=_ref("field://survey/2026-11-10", text, None),
        )

    for a in [*model.nodes(), *model.edges()]:
        if model.zone_of(a.id) != GREEN_ZONE:
            continue
        obs.append(check(a, "exists", {"kind": a.kind}, f"verificat in teren: {a.kind} conform GIS"))
        obs.append(check(a, "position", {"route": "as_gis"}, "pozitie verificata, conform GIS"))
        attr = next(((k, v) for k, v in a.attrs.items() if isinstance(v, (str, int, float))), None)
        if attr:
            obs.append(
                check(a, "attribute", {"attribute": attr[0], "value": attr[1]}, f"{attr[0]} = {attr[1]}")
            )
        path = model.upstream_path(a.id)
        if path:
            obs.append(check(a, "connectivity", {"parent": path[-1]}, f"alimentat din {path[-1]}"))
    # D. a recent field survey in the demo zone finds several LV cables off their GIS route (red zone)
    moved = [
        e
        for e in model.edges()
        if model.zone_of(e.id) == DEMO_ZONE and e.kind != "service_drop" and e.id != "E-0451"
    ][:RED_ZONE_MOVES]
    for i, e in enumerate(moved):
        off = 6.0 + (i % 5)
        obs.append(
            Observation(
                source_id="field_crew",
                lineage_id=f"FC-1105-{e.id}",
                observed_at="2026-11-05T10:00:00+02:00",
                target_asset_id=e.id,
                geom={"type": "LineString", "coordinates": _shift_line(e.geom["coordinates"], off)},
                claim="position",
                value={"route": "proposed", "offset_m": off},
                position_sigma_m=2.0,
                raw_ref=_ref(
                    "field://survey/2026-11-05", f"traseu real deviat cu {off:.0f} m fata de GIS", None
                ),
            )
        )
    return obs


def summarize(obs: list[Observation]) -> dict[str, Any]:
    out: dict[str, int] = {}
    for o in obs:
        out[o.source_id] = out.get(o.source_id, 0) + 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the demo state (make demo-data / make demo-real).")
    ap.add_argument(
        "--real", action="store_true", help="build real-data demo state from cache (T-54, R-p1-013)"
    )
    ap.add_argument("--seed", type=int, default=int(os.environ.get("DEMO_SEED", "42")))
    ap.add_argument("--mode", choices=["overlay", "sample", "fixture"], default=None)
    ap.add_argument("--no-db", action="store_true", help="stop before writing to Postgres")
    a = ap.parse_args()
    try:
        if a.real:
            build_real(a.no_db)
        else:
            build(a.seed, a.mode, a.no_db)
    except Exception as exc:  # one clear line for the presenter, full trace for the developer
        _say("FAILED", f"{type(exc).__name__}: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    sys.exit(main())
