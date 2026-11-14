"""Tests for human review decisions on imagery detections, lane rules and fast rescore (T-83, R-p1-006)."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import pytest

from gridtrust.contracts.evidence import Observation, RawRef, load_sources, load_trust_config
from gridtrust.contracts.network import Node
from gridtrust.db import connect
from gridtrust.engine import review, service
from gridtrust.engine.discrepancy import detect
from gridtrust.engine.match import match_observations
from gridtrust.lake import add_observations, get_sources, seed_sources


class MockNet:
    def __init__(self, nodes):
        self._nodes = nodes

    def nodes(self):
        return self._nodes

    def edges(self):
        return []

    def clients(self):
        return []

    def techspecs(self):
        return {}

    def graph(self):
        import networkx as nx

        g = nx.Graph()
        for n in self._nodes:
            g.add_node(n.id)
        return g

    def upstream_path(self, aid: str):
        return [aid]

    def get(self, aid: str):
        for n in self._nodes:
            if n.id == aid:
                return n
        return None

    def zone_of(self, aid: str):
        return "Z-01"


def test_imagery_lane_field_when_sigma_gt_5():
    net = MockNet([])
    sources = load_sources()
    cfg = load_trust_config()
    now = datetime(2026, 11, 15, tzinfo=UTC)

    # 1. Detection with sigma = 15m (single-view fallback) -> must go to field lane
    obs_single = Observation(
        id="OBS-FIELD-1",
        source_id="imagery_detection",
        observed_at="2026-11-15T10:00:00Z",
        geom={"type": "Point", "coordinates": [26.065, 44.280]},
        claim="exists",
        value={"kind": "pole"},
        extractor_confidence=0.95,
        position_sigma_m=15.0,
        raw_ref=RawRef(uri="test:1", snippet="single view"),
    )
    matches_single = match_observations(net, [obs_single], sources, cfg)
    disc_single = detect(net, [obs_single], matches_single, sources, cfg, now)
    assert len(disc_single) == 1
    assert disc_single[0].lane == "field"

    # 2. Detection with sigma = 2.5m (triangulated) with high confidence -> desk lane
    obs_tri = Observation(
        id="OBS-TRI-1",
        source_id="imagery_detection",
        observed_at="2026-11-15T10:00:00Z",
        geom={"type": "Point", "coordinates": [26.065, 44.280]},
        claim="exists",
        value={"kind": "pole"},
        extractor_confidence=0.95,
        position_sigma_m=2.5,
        raw_ref=RawRef(uri="test:2", snippet="triangulated"),
    )
    matches_tri = match_observations(net, [obs_tri], sources, cfg)
    disc_tri = detect(net, [obs_tri], matches_tri, sources, cfg, now)
    assert len(disc_tri) == 1
    assert disc_tri[0].lane in ("desk", "batch")


@pytest.mark.db
def test_reject_imagery_detection_refutes_and_lowers_reliability(testdb):
    seed_sources(testdb)
    sources_before = get_sources(testdb)
    img_src_before = sources_before["imagery_detection"]
    initial_mean = img_src_before.mean

    obs = Observation(
        source_id="imagery_detection",
        observed_at="2026-11-15T10:00:00Z",
        geom={"type": "Point", "coordinates": [26.065, 44.280]},
        claim="exists",
        value={"kind": "pole"},
        extractor_confidence=0.80,
        position_sigma_m=3.0,
        raw_ref=RawRef(uri="test:img", snippet="test detection"),
    )
    ingest_res = add_observations([obs], database=testdb)
    obs_id = ingest_res["ids"][0]

    # Rebuild to generate discrepancy
    service.rebuild(database=testdb)
    with connect(testdb) as conn:
        discs = conn.execute(
            "select id, supporting, status from gold.discrepancies where %s = any(supporting)",
            (obs_id,),
        ).fetchall()
        assert len(discs) >= 1
        disc_id = discs[0]["id"]

    # Reject the discrepancy
    res = review.decide(
        discrepancy_id=disc_id,
        outcome="reject",
        method="desk",
        actor="reviewer@gridtrust.ro",
        role="reviewer",
        note="False positive utility pole detection",
        database=testdb,
    )
    assert res["assets_changed"] >= 0

    # Verify observation was marked refuted
    with connect(testdb) as conn:
        obs_row = conn.execute(
            "select status from silver.observations where id = %s",
            (obs_id,),
        ).fetchone()
        assert obs_row["status"] == "refuted"

        # Verify source reliability dropped
        src_row = conn.execute(
            "select alpha, beta from silver.sources where id = 'imagery_detection'"
        ).fetchone()
        mean_after = src_row["alpha"] / (src_row["alpha"] + src_row["beta"])
        assert mean_after < initial_mean


@pytest.mark.db
def test_rescore_speed_under_two_seconds(testdb):
    seed_sources(testdb)
    t0 = time.time()
    res = service.rebuild(database=testdb)
    elapsed = time.time() - t0
    assert elapsed < 2.0, f"Rescore took {elapsed:.3f}s, expected under 2.0s"
    assert "assets_changed" in res
