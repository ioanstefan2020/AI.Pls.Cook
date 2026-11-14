"""R-013: discrepancy detection (6 kinds), confidence = P(GIS wrong) and review lanes."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pyproj import Transformer

from gridtrust.contracts.evidence import Observation, RawRef, load_sources, load_trust_config
from gridtrust.contracts.network import load_network
from gridtrust.engine.discrepancy import detect
from gridtrust.engine.match import match_observations
from gridtrust.engine.trust import evidence_weight, fuse, gis_prior

MINI = str(Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini")
NOW = datetime(2026, 11, 14, 12, 0, tzinfo=UTC)
OBSERVED = "2026-10-25T10:00:00+03:00"

_TO_M = Transformer.from_crs(4326, 3844, always_xy=True)
_TO_DEG = Transformer.from_crs(3844, 4326, always_xy=True)


def shift(lon: float, lat: float, dx_m: float, dy_m: float = 0.0) -> list[float]:
    """Move a WGS84 point by (dx, dy) metres in EPSG:3844."""
    x, y = _TO_M.transform(lon, lat)
    lo, la = _TO_DEG.transform(x + dx_m, y + dy_m)
    return [lo, la]


def shift_coords(coords: list[list[float]], dx_m: float, dy_m: float = 0.0) -> list[list[float]]:
    return [shift(c[0], c[1], dx_m, dy_m) for c in coords]


def midpoint(a: list[float], b: list[float]) -> list[float]:
    (ax, ay), (bx, by) = _TO_M.transform(*a), _TO_M.transform(*b)
    lo, la = _TO_DEG.transform((ax + bx) / 2, (ay + by) / 2)
    return [lo, la]


def obs(
    oid: str,
    source_id: str,
    claim: str,
    *,
    target: str | None = None,
    geom: dict | None = None,
    value: dict | None = None,
    sigma: float | None = None,
    lineage: str | None = None,
    observed_at: str = OBSERVED,
    q: float = 1.0,
) -> Observation:
    return Observation(
        id=oid,
        source_id=source_id,
        lineage_id=lineage,
        observed_at=observed_at,
        target_asset_id=target,
        geom=geom,
        claim=claim,
        value=value or {},
        extractor_confidence=q,
        position_sigma_m=sigma,
        raw_ref=RawRef(uri=f"test://{oid}"),
    )


NET = load_network(MINI)
SOURCES = load_sources()
CFG = load_trust_config()

E0451 = [[26.1021, 44.4305], [26.1025, 44.4308], [26.1026, 44.431]]
P0101 = [26.10228, 44.43062]
P0102 = [26.10246, 44.43074]
P0220 = [26.10275, 44.43355]


def line(coords):
    return {"type": "LineString", "coordinates": coords}


def point(c):
    return {"type": "Point", "coordinates": c}


def run(observations):
    ms = match_observations(NET, observations, SOURCES, CFG)
    return detect(NET, observations, ms, SOURCES, CFG, NOW)


def non_stale(ds):
    return [d for d in ds if d.kind != "stale"]


def wo(oid, dx, sigma):
    return obs(
        oid,
        "work_order",
        "position",
        target="E-0451",
        geom=line(shift_coords(E0451, dx)),
        sigma=sigma,
        lineage="WO-2291",
        q=0.86,
    )


def test_R013_moved_14m_sigma3_desk():
    o = wo("OBS-77", 14, 3)
    (d,) = non_stale(run([o]))
    assert d.kind == "moved" and d.asset_id == "E-0451" and d.zone_id == "Z-N-PT-0012"
    assert d.supporting == ["OBS-77"] and d.contradicting == []
    pc = d.proposed_change
    assert pc["type"] == "Feature" and pc["geometry"] == o.geom
    assert pc["properties"]["diff"]["geom"] == "rerouted"
    assert 13.5 < pc["properties"]["diff"]["max_offset_m"] < 14.5
    w = evidence_weight(o, SOURCES["work_order"], NOW, CFG)
    p0, _ = gis_prior("2019-03-11", NOW, CFG)
    assert abs(d.confidence - (1 - fuse(p0, [-w]))) < 1e-6
    assert CFG.field_max_conf <= d.confidence < CFG.batch_min_conf
    assert d.lane == "desk"
    assert d.impact_clients >= 1  # clients downstream of the cable E-0451


def test_R013_same_offset_sigma30_not_moved():
    assert non_stale(run([wo("OBS-78", 14, None)])) == []


def test_R013_sub_metre_offset_nothing():
    assert non_stale(run([wo("OBS-79", 0.6, 3)])) == []


def test_R013_missing_in_gis_pole():
    o = obs("MP-9", "mapillary", "exists", geom=point(shift(*P0220, 0, 60)), value={"kind": "pole"})
    (d,) = non_stale(run([o]))
    assert d.kind == "missing_in_gis" and d.asset_id is None and d.supporting == ["MP-9"]
    w = evidence_weight(o, SOURCES["mapillary"], NOW, CFG)
    assert abs(d.confidence - (1 - fuse(CFG.prior_missing_in_gis, [-w]))) < 1e-6
    assert d.proposed_change["geometry"] == o.geom
    assert d.zone_id is not None


def test_R013_ghost_two_strong_lineages_batch():
    a = obs("FC-1", "field_crew", "absent", target="N-P-0110", lineage="FC-1")
    b = obs("PIF-1", "pif", "absent", target="N-P-0110", lineage="PRJ-9")
    (d,) = non_stale(run([a, b]))
    assert d.kind == "ghost_in_gis" and d.asset_id == "N-P-0110"
    assert d.confidence >= CFG.batch_min_conf and d.lane == "batch"
    assert d.supporting == ["FC-1", "PIF-1"]


def test_R013_ghost_same_lineage_not_batch():
    a = obs("ATR-1", "atr", "absent", target="N-P-0110", lineage="PRJ-1")
    b = obs("PIF-1", "pif", "absent", target="N-P-0110", lineage="PRJ-1")
    (d,) = non_stale(run([a, b]))
    assert d.kind == "ghost_in_gis" and d.lane != "batch"


def test_R013_strong_disagreement_field():
    a = obs("FC-2", "field_crew", "absent", target="N-P-0109")
    b = obs("PIF-2", "pif", "exists", target="N-P-0109")
    (d,) = non_stale(run([a, b]))
    assert d.kind == "ghost_in_gis" and d.lane == "field"
    assert d.supporting == ["FC-2"] and d.contradicting == ["PIF-2"]


def test_R013_ambiguous_never_merged():
    o = obs("MP-3", "mapillary", "absent", geom=point(midpoint(P0101, P0102)), value={"kind": "pole"})
    assert non_stale(run([o])) == []


def test_R013_attribute_mismatch_material():
    o = obs(
        "FC-3", "field_crew", "attribute", target="E-0451", value={"attribute": "material", "value": "Cu"}
    )
    (d,) = non_stale(run([o]))
    assert d.kind == "attribute_mismatch" and d.asset_id == "E-0451"
    assert d.proposed_change["properties"]["diff"] == {"attribute": "material", "gis": "Al", "proposed": "Cu"}


def test_R013_connectivity_mismatch_client():
    o = obs("SM-1", "smart_meter", "connectivity", target="C-000123", value={"parent": "N-PT-0013"})
    (d,) = non_stale(run([o]))
    assert d.kind == "connectivity_mismatch" and d.asset_id == "N-SP-0123"
    assert d.zone_id == "Z-N-PT-0012" and d.impact_clients == 1
    diff = d.proposed_change["properties"]["diff"]
    assert diff == {"parent": "N-PT-0013", "gis_parent": "N-PT-0012"}


def test_R013_stale_old_gis_no_evidence_field():
    ds = run([wo("OBS-80", 0.6, 3)])
    stale = {d.asset_id: d for d in ds if d.kind == "stale"}
    d = stale["N-P-0220"]  # 2018-09-01, > 1825 days before NOW, no evidence
    p0, _ = gis_prior("2018-09-01", NOW, CFG)
    assert d.lane == "field" and d.supporting == [] and abs(d.confidence - (1 - p0)) < 1e-6
    assert "N-SP-0123" not in stale  # 2022-04-10: younger than stale_days
    assert "E-0451" not in stale  # old, but a work order observed it inside the coverage window


def test_R013_refuted_observation_ignored():
    o = wo("OBS-81", 14, 3).model_copy(update={"status": "refuted"})
    assert non_stale(run([o])) == []


def test_R013_ids_deterministic_and_sorted():
    obs_list = [
        obs("SM-1", "smart_meter", "connectivity", target="C-000123", value={"parent": "N-PT-0013"}),
        wo("OBS-77", 14, 3),
        obs("FC-1", "field_crew", "absent", target="N-P-0110"),
    ]
    a, b = run(obs_list), run(list(reversed(obs_list)))
    assert [(d.id, d.kind, d.asset_id) for d in a] == [(d.id, d.kind, d.asset_id) for d in b]
    assert [d.id for d in a] == [f"D-{i:04d}" for i in range(1, len(a) + 1)]
    keys = [(d.kind, d.asset_id or "") for d in a]
    assert keys == sorted(keys)


def test_R013_injected_fuse_is_used():
    o = wo("OBS-77", 14, 3)
    ms = match_observations(NET, [o], SOURCES, CFG)
    ds = detect(NET, [o], ms, SOURCES, CFG, NOW, fuse=lambda p0, ws: 0.0)
    (d,) = non_stale(ds)
    assert d.confidence == 1.0 and d.lane == "desk"  # one lineage: never batch
