"""Tests for imagery engine source, coverage-aware absent claims and DATA_MODE=real (T-82, R-p1-006)."""

from __future__ import annotations

from gridtrust.contracts.network import Node
from gridtrust.detection.detector import ImageRecord
from gridtrust.detection.triangulate import DetectedAsset
from gridtrust.detection.triangulate import to_3844 as _to_3844
from gridtrust.engine.imagery import build_imagery_observations


class MockNetwork:
    """Mock network for testing coverage-aware absent claims."""

    def __init__(self, nodes: list[Node]):
        self._nodes = nodes

    def nodes(self) -> list[Node]:
        return self._nodes

    def edges(self) -> list:
        return []

    def clients(self) -> list:
        return []

    def techspecs(self) -> dict:
        return {}

    def graph(self):
        import networkx as nx

        g = nx.Graph()
        for n in self._nodes:
            g.add_node(n.id)
        return g

    def upstream_path(self, aid: str) -> list[str]:
        return [aid]

    def get(self, aid: str):
        for n in self._nodes:
            if n.id == aid:
                return n
        return None

    def zone_of(self, aid: str) -> str | None:
        return "Z-01"


def test_build_imagery_observations_exists_and_transformer():
    da = DetectedAsset(
        id="DA-0001",
        kind="pole",
        has_transformer=True,
        geom={"type": "Point", "coordinates": [26.0654, 44.2806]},
        geom_m=[583120.4, 301845.2],
        sigma_m=2.8,
        score=0.88,
        n_images=3,
        method="triangulated",
        detections=["det:1", "det:2"],
        images=["img:1", "img:2"],
        first_seen="2025-01-01",
        last_seen="2025-06-01",
    )

    obs = build_imagery_observations([da])
    assert len(obs) == 2

    exists_obs = [o for o in obs if o.claim == "exists"][0]
    assert exists_obs.source_id == "imagery_detection"
    assert exists_obs.lineage_id == "DA-0001"
    assert exists_obs.position_sigma_m == 2.8
    assert exists_obs.extractor_confidence == 0.88
    assert exists_obs.value == {"kind": "pole"}

    tx_obs = [o for o in obs if o.claim == "attribute"][0]
    assert tx_obs.source_id == "imagery_detection"
    assert tx_obs.value == {"attribute": "has_transformer", "value": True}


def test_coverage_aware_absent_claim_emitted():
    # GIS pole at lon=26.0650, lat=44.2800
    gis_pole = Node(
        id="N-POLE-99",
        kind="pole",
        voltage="LV",
        geom={"type": "Point", "coordinates": [26.0650, 44.2800]},
        code="P-99",
        name="Pole 99",
        attrs={},
        source="gis",
    )
    net = MockNetwork([gis_pole])

    # 2 camera positions South of the pole (about 12m away) looking North (compass 0 deg)
    # Pole is directly ahead of both cameras
    img1 = ImageRecord(
        id="mly:cam1",
        captured_at="2025-08-01T10:00:00Z",
        lon=26.0650,
        lat=44.2799,
        compass_deg=0.0,
        camera_type="perspective",
        hfov_deg=80.0,
        thumb_path="dummy1.jpg",
    )
    img2 = ImageRecord(
        id="mly:cam2",
        captured_at="2025-08-01T10:00:05Z",
        lon=26.06502,
        lat=44.27989,
        compass_deg=0.0,
        camera_type="perspective",
        hfov_deg=80.0,
        thumb_path="dummy2.jpg",
    )

    # No detected assets nearby
    obs = build_imagery_observations(detected_assets=[], images=[img1, img2], network=net)
    absent_obs = [o for o in obs if o.claim == "absent"]
    assert len(absent_obs) == 1
    assert absent_obs[0].target_asset_id == "N-POLE-99"
    assert absent_obs[0].source_id == "imagery_detection"
    assert "no pole detected" in absent_obs[0].raw_ref.snippet


def test_coverage_absent_not_emitted_when_camera_views_less_than_two():
    gis_pole = Node(
        id="N-POLE-99",
        kind="pole",
        voltage="LV",
        geom={"type": "Point", "coordinates": [26.0650, 44.2800]},
        code="P-99",
        name="Pole 99",
        attrs={},
        source="gis",
    )
    net = MockNetwork([gis_pole])

    # Only 1 camera view
    img1 = ImageRecord(
        id="mly:cam1",
        captured_at="2025-08-01T10:00:00Z",
        lon=26.0650,
        lat=44.2799,
        compass_deg=0.0,
        camera_type="perspective",
        hfov_deg=80.0,
        thumb_path="dummy1.jpg",
    )

    obs = build_imagery_observations(detected_assets=[], images=[img1], network=net)
    absent_obs = [o for o in obs if o.claim == "absent"]
    assert len(absent_obs) == 0


def test_coverage_absent_not_emitted_when_detected_asset_present():
    gis_pole = Node(
        id="N-POLE-99",
        kind="pole",
        voltage="LV",
        geom={"type": "Point", "coordinates": [26.0650, 44.2800]},
        code="P-99",
        name="Pole 99",
        attrs={},
        source="gis",
    )
    net = MockNetwork([gis_pole])

    img1 = ImageRecord(
        id="mly:cam1",
        captured_at="2025-08-01T10:00:00Z",
        lon=26.0650,
        lat=44.2799,
        compass_deg=0.0,
        thumb_path="dummy1.jpg",
    )
    img2 = ImageRecord(
        id="mly:cam2",
        captured_at="2025-08-01T10:00:05Z",
        lon=26.06502,
        lat=44.27989,
        compass_deg=0.0,
        thumb_path="dummy2.jpg",
    )

    # Detected asset right at the pole position
    node_x, node_y = _to_3844(26.0650, 44.2800)
    da = DetectedAsset(
        id="DA-0001",
        kind="pole",
        geom={"type": "Point", "coordinates": [26.0650, 44.2800]},
        geom_m=[node_x, node_y],
        sigma_m=2.0,
        score=0.9,
        n_images=2,
        method="triangulated",
    )

    obs = build_imagery_observations(detected_assets=[da], images=[img1, img2], network=net)
    absent_obs = [o for o in obs if o.claim == "absent"]
    assert len(absent_obs) == 0


def test_imagery_detection_discrepancy_and_trust():
    from datetime import UTC, datetime

    from gridtrust.contracts.evidence import load_sources, load_trust_config
    from gridtrust.engine.discrepancy import detect
    from gridtrust.engine.match import match_observations
    from gridtrust.engine.trust import TrustEngine

    gis_pole = Node(
        id="N-POLE-1",
        kind="pole",
        voltage="LV",
        geom={"type": "Point", "coordinates": [26.0650, 44.2800]},
        code="P-1",
        name="Pole 1",
        attrs={},
        source="gis",
    )
    net = MockNetwork([gis_pole])
    sources = load_sources()
    cfg = load_trust_config()
    now = datetime(2026, 11, 15, tzinfo=UTC)

    # 1. New pole detected ~80m away -> should be detected as missing_in_gis
    new_pole = DetectedAsset(
        id="DA-NEW-01",
        kind="pole",
        geom={"type": "Point", "coordinates": [26.0660, 44.2805]},
        geom_m=list(_to_3844(26.0660, 44.2805)),
        sigma_m=2.5,
        score=0.92,
        n_images=3,
        method="triangulated",
    )

    obs = build_imagery_observations(detected_assets=[new_pole], images=[], network=net)
    assert len(obs) == 1
    assert obs[0].source_id == "imagery_detection"

    matches = match_observations(net, obs, sources, cfg)
    assert len(matches) == 1
    # Match method should be 'none' since no GIS pole is within sigma
    assert matches[0].method == "none"

    discrepancies = detect(net, obs, matches, sources, cfg, now)
    missing = [d for d in discrepancies if d.kind == "missing_in_gis"]
    assert len(missing) == 1
    assert missing[0].confidence > 0.5
    assert len(missing[0].supporting) == 1

    # Check trust engine scoring with imagery detection
    engine = TrustEngine(net, obs, matches, sources, cfg, now)
    trust_scores = engine.trust_for(["N-POLE-1"])
    assert "N-POLE-1" in trust_scores
