"""R-015: zone trust aggregates assets by criticality, client connectivity trust is the path minimum.
Uses the fixture network data/fixtures/mini; everything in memory."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from gridtrust.contracts.evidence import Observation, RawRef, load_sources, load_trust_config
from gridtrust.contracts.network import Node, load_network
from gridtrust.engine.trust import TrustEngine, gis_prior

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=timezone(timedelta(hours=2)))
FIXTURE = str(Path(__file__).resolve().parents[3] / "data" / "fixtures" / "mini")


@dataclass(frozen=True)
class FakeMatch:
    """Same fields as engine.match.Match (T-21); the tests build matches themselves."""

    obs_id: str
    asset_id: str | None
    claim: str
    y: int
    method: str = "id"
    distance_m: float | None = None
    candidates: tuple[str, ...] = ()


class OneAssetNetwork:
    """Smallest network: one node with a chosen gis_last_update."""

    def __init__(self, gis_last_update: str | None, asset_id: str = "N-1", kind: str = "pole") -> None:
        self.node = Node(
            id=asset_id,
            kind=kind,
            geom={"type": "Point", "coordinates": [26.1, 44.43]},
            gis_last_update=gis_last_update,
        )

    def get(self, asset_id: str):
        return self.node if asset_id == self.node.id else None

    def nodes(self):
        return [self.node]

    def edges(self):
        return []

    def clients(self):
        return []

    def upstream_path(self, asset_id: str):
        return []

    def zone_of(self, asset_id: str):
        return None


def obs(
    obs_id: str,
    source_id: str,
    claim: str,
    days_ago: float = 0,
    lineage: str | None = None,
    status: str = "active",
    q: float = 1.0,
    asset_id: str | None = "N-1",
) -> Observation:
    return Observation(
        id=obs_id,
        source_id=source_id,
        lineage_id=lineage,
        observed_at=(NOW - timedelta(days=days_ago)).isoformat(),
        target_asset_id=asset_id,
        claim=claim,
        extractor_confidence=q,
        status=status,
        raw_ref=RawRef(uri=f"test://{obs_id}"),
    )


def match(o: Observation, y: int, asset_id: str | None = "N-1") -> FakeMatch:
    return FakeMatch(obs_id=o.id, asset_id=asset_id, claim=o.claim, y=y)


CFG = load_trust_config()
SOURCES = load_sources()
ZONE = "Z-N-PT-0012"
CABLE = "E-0451"  # LV cable N-PT-0012 -> N-CD-0031, GIS 2019-03-11
CLIENT_NODE = "N-SP-0123"  # client C-000123, fed through E-0901, N-CD-0031, E-0451


@pytest.fixture(scope="module")
def network():
    return load_network(FIXTURE)


def demo_evidence():
    wo = obs("OBS-77", "work_order", "position", days_ago=20, lineage="WO-2291", asset_id=CABLE)
    atr = obs("OBS-81", "atr", "position", days_ago=60, lineage="ATR-5530", asset_id=CABLE)
    observations = [wo, atr]
    return observations, [match(o, -1, asset_id=CABLE) for o in observations]


def build(network, with_evidence: bool) -> TrustEngine:
    observations, matches = demo_evidence() if with_evidence else ([], [])
    return TrustEngine(network, observations, matches, SOURCES, CFG, NOW)


def criticality(asset) -> float:
    # trust.yaml: PT 5, MV edge 3, LV edge 2, boxes and switch 2, pole 1, service point 1
    if hasattr(asset, "from_node"):
        return {"MV": 3, "HV": 3}.get(asset.voltage, 2)
    return {"transformer_post": 5, "pole_transformer": 5, "substation": 5, "distribution_box": 2,
            "branch_box": 2, "switch": 2, "pole": 1, "service_point": 1}[asset.kind]  # fmt: skip


def zone_assets(network, zone_id):
    return [a for a in [*network.nodes(), *network.edges()] if network.zone_of(a.id) == zone_id]


def test_R015_client_connectivity_trust_is_the_minimum_along_the_path_to_the_pt(network):
    path = network.upstream_path(CLIENT_NODE)
    assert path == ["N-SP-0123", "E-0901", "N-CD-0031", "E-0451", "N-PT-0012"]
    e = build(network, with_evidence=True)
    scores = {a: t.score for a, t in e.trust_for(path).items()}
    # the contradicted 2019 cable is the weakest link: T = 0.8 * 53.09 + 0.2 * 18.69 = 46.2
    assert scores[CABLE] == pytest.approx(46.2, abs=0.05)
    assert e.path_trust(CLIENT_NODE) == min(scores.values()) == scores[CABLE]
    assert e.client_trust("C-000123") == scores[CABLE]
    # the service point alone is newer (2022) and scores higher than its path
    assert scores[CLIENT_NODE] > e.path_trust(CLIENT_NODE)
    assert e.client_trust("no-such-client") is None


def test_R015_path_minimum_without_evidence_is_the_oldest_asset_on_the_path(network):
    e = build(network, with_evidence=False)
    path = network.upstream_path(CLIENT_NODE)
    # no evidence: every asset scores 100 * p0, so the minimum is the oldest GIS record on the path
    expected = min(round(100 * gis_prior(network.get(a).gis_last_update, NOW, CFG)[0], 1) for a in path)
    assert e.path_trust(CLIENT_NODE) == expected


def test_R015_zone_trust_is_the_criticality_weighted_mean(network):
    e = build(network, with_evidence=True)
    assets = zone_assets(network, ZONE)
    assert {a.kind for a in assets} >= {"transformer_post", "pole", "distribution_box", "service_point"}
    scores = {a: t.score for a, t in e.trust_for([a.id for a in assets]).items()}
    # zone trust = sum(criticality * T_asset) / sum(criticality)
    expected = sum(criticality(a) * scores[a.id] for a in assets) / sum(criticality(a) for a in assets)
    z = e.zone_trust([ZONE])[ZONE]
    assert z["trust"] == pytest.approx(expected, abs=0.05)
    assert set(z) == {"trust", "coverage", "band", "weakest_asset_id"}
    assert z["weakest_asset_id"] == CABLE
    assert z["coverage"] == 2  # lineages WO-2291 and ATR-5530
    assert z["band"] == ("green" if z["trust"] >= 80 else "amber" if z["trust"] >= 50 else "red")


def test_R015_criticality_weights_come_from_trust_yaml(network):
    # the same loss on the PT (weight 5) pulls the zone down more than on a pole (weight 1)
    def zone_with_contradiction(asset_id: str) -> float:
        o = obs("O1", "field_crew", "exists", asset_id=asset_id)
        e = TrustEngine(network, [o], [match(o, -1, asset_id=asset_id)], SOURCES, CFG, NOW)
        return e.zone_trust([ZONE])[ZONE]["trust"]

    base = build(network, with_evidence=False).zone_trust([ZONE])[ZONE]["trust"]
    assert zone_with_contradiction("N-PT-0012") < zone_with_contradiction("N-P-0101") < base
    # a config with pole weight 0 ignores the pole completely
    cfg0 = CFG.model_copy(update={"criticality": {**CFG.criticality, "pole": 0}})
    o = obs("O1", "field_crew", "exists", asset_id="N-P-0101")
    with_pole = TrustEngine(network, [o], [match(o, -1, asset_id="N-P-0101")], SOURCES, cfg0, NOW)
    without = TrustEngine(network, [], [], SOURCES, cfg0, NOW)
    assert with_pole.zone_trust([ZONE])[ZONE]["trust"] == without.zone_trust([ZONE])[ZONE]["trust"]


def test_R015_zone_without_coverage_is_grey_and_names_its_weakest_asset(network):
    e = build(network, with_evidence=False)
    zones = e.zone_trust()
    assert set(zones) == {"Z-N-PT-0012", "Z-N-PT-0013", "Z-N-PT-0014"}
    for zone_id, z in zones.items():
        assert (z["band"], z["coverage"]) == ("grey", 0)
        assets = zone_assets(network, zone_id)
        scores = {a: t.score for a, t in e.trust_for([a.id for a in assets]).items()}
        assert z["weakest_asset_id"] == min(scores, key=lambda a: (scores[a], a))
        assert 50 <= z["trust"] <= 90


def test_R015_evidence_in_one_zone_leaves_the_other_zones_unchanged(network):
    before = build(network, with_evidence=False).zone_trust()
    after = build(network, with_evidence=True).zone_trust()
    assert after[ZONE]["trust"] < before[ZONE]["trust"]
    assert after[ZONE]["band"] != "grey"
    assert after["Z-N-PT-0013"] == before["Z-N-PT-0013"]
    assert after["Z-N-PT-0014"] == before["Z-N-PT-0014"]


def test_R015_zone_coverage_counts_a_lineage_once_across_assets(network):
    # one project (lineage PRJ-9) observed on two assets of the zone -> zone coverage 1
    a = obs("O1", "pif", "exists", lineage="PRJ-9", asset_id=CABLE)
    b = obs("O2", "pif", "exists", lineage="PRJ-9", asset_id="N-CD-0031")
    matches = [match(a, +1, asset_id=CABLE), match(b, +1, asset_id="N-CD-0031")]
    z = TrustEngine(network, [a, b], matches, SOURCES, CFG, NOW).zone_trust([ZONE])[ZONE]
    assert z["coverage"] == 1


def test_R015_unknown_or_empty_zone_has_no_trust():
    e = TrustEngine(OneAssetNetwork("2019-03-11"), [], [], SOURCES, CFG, NOW)
    assert e.zone_trust() == {}
    assert e.zone_trust(["Z-none"]) == {
        "Z-none": {"trust": None, "coverage": 0, "band": "grey", "weakest_asset_id": None}
    }
