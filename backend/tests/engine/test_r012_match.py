"""R-012: observation -> GIS asset matching (by ID, spatial in EPSG:3844, topological) and y per claim."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pyproj import Transformer

from gridtrust.contracts.evidence import Observation, RawRef, load_sources, load_trust_config
from gridtrust.contracts.network import load_network
from gridtrust.engine.match import Match, match_observations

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


def one(o) -> Match:
    (m,) = match_observations(NET, [o], SOURCES, CFG)
    return m


def line(coords):
    return {"type": "LineString", "coordinates": coords}


def point(c):
    return {"type": "Point", "coordinates": c}


def test_R012_position_14m_sigma3_is_moved():
    o = obs("WO-1", "work_order", "position", target="E-0451", geom=line(shift_coords(E0451, 14)), sigma=3)
    m = one(o)
    assert m.method == "id" and m.asset_id == "E-0451" and m.claim == "position"
    assert 13.5 < m.distance_m < 14.5
    assert m.y == -1


def test_R012_position_14m_sigma30_address_geocode_supports():
    o = obs("WO-2", "work_order", "position", target="E-0451", geom=line(shift_coords(E0451, 14)))
    m = one(o)
    assert m.asset_id == "E-0451" and m.y == 1  # threshold max(1, 2*30) = 60 m


def test_R012_position_sub_metre_supports():
    o = obs("WO-3", "work_order", "position", target="E-0451", geom=line(shift_coords(E0451, 0.6)), sigma=3)
    m = one(o)
    assert m.distance_m < 1 and m.y == 1


def test_R012_client_code_and_pod_resolve_to_node():
    a = one(obs("SM-1", "smart_meter", "connectivity", target="C-000123", value={"parent": "N-PT-0012"}))
    b = one(obs("SM-2", "smart_meter", "connectivity", target="POD-RO-000123", value={"parent": "N-PT-0013"}))
    assert (a.asset_id, a.method, a.y) == ("N-SP-0123", "id", 1)
    assert (b.asset_id, b.method, b.y) == ("N-SP-0123", "id", -1)


def test_R012_spatial_nearest_compatible_pole():
    o = obs("MP-1", "mapillary", "exists", geom=point(shift(*P0220, 3)), value={"kind": "pole"})
    m = one(o)
    assert (m.asset_id, m.method, m.y) == ("N-P-0220", "spatial", 1)
    assert 2.5 < m.distance_m < 3.5


def test_R012_no_asset_near_is_none():
    o = obs("MP-2", "mapillary", "exists", geom=point(shift(*P0220, 0, 60)), value={"kind": "pole"})
    m = one(o)
    assert m.asset_id is None and m.method == "none" and m.y == -1


def test_R012_ambiguous_between_two_poles():
    o = obs("MP-3", "mapillary", "exists", geom=point(midpoint(P0101, P0102)), value={"kind": "pole"})
    m = one(o)
    assert m.method == "ambiguous" and m.asset_id is None and m.y == 0
    assert set(m.candidates) == {"N-P-0101", "N-P-0102"}


def test_R012_topological_hint_resolves_ambiguity():
    # N-P-0102 hangs off N-P-0101, so only N-P-0102 has N-P-0101 upstream.
    o = obs(
        "MP-4",
        "mapillary",
        "exists",
        geom=point(midpoint(P0101, P0102)),
        value={"kind": "pole", "parent": "N-P-0101"},
    )
    m = one(o)
    assert (m.method, m.asset_id, m.y) == ("topological", "N-P-0102", 1)


def test_R012_absent_contradicts_exists():
    m = one(obs("FC-1", "field_crew", "absent", target="N-P-0110"))
    assert (m.asset_id, m.claim, m.y) == ("N-P-0110", "absent", -1)


def test_R012_attribute_equal_different_unknown():
    same = one(
        obs("A1", "field_crew", "attribute", target="E-0451", value={"attribute": "material", "value": "al"})
    )
    diff = one(
        obs("A2", "field_crew", "attribute", target="E-0451", value={"attribute": "material", "value": "Cu"})
    )
    spec = one(obs("A3", "pif", "attribute", target="E-0451", value={"attribute": "length_m", "value": 96.4}))
    unk = one(
        obs("A4", "field_crew", "attribute", target="E-0451", value={"attribute": "colour", "value": "red"})
    )
    assert (same.y, diff.y, spec.y, unk.y) == (1, -1, 1, 0)


def test_R012_order_is_preserved_and_ids_assigned():
    o1 = obs("X1", "field_crew", "exists", target="N-P-0101")
    o2 = obs(None, "field_crew", "exists", target="N-P-0102")
    ms = match_observations(NET, [o1, o2], SOURCES, CFG)
    assert [m.obs_id for m in ms] == ["X1", "OBS-IDX-1"]
