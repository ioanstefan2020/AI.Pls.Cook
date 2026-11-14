"""R-014: trust per asset follows MASTER-PLAN section 8 + 8.1 (prior, log-odds fusion, decay, lineage
dedup, bands, coverage, explanations). Expected numbers are computed by hand next to each test."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

import pytest

from gridtrust.contracts.evidence import (
    Observation,
    RawRef,
    Source,
    TrustProvider,
    load_sources,
    load_trust_config,
)
from gridtrust.contracts.network import Node
from gridtrust.engine.trust import TrustEngine, evidence_weight, fuse, gis_prior

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=timezone(timedelta(hours=2)))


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
TODAY = NOW.date().isoformat()  # 2026-11-14


def logit(p: float) -> float:
    return math.log(p / (1 - p))


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def engine(gis_date, pairs, sources=SOURCES, verified=None, network=None) -> TrustEngine:
    """pairs = [(observation, y)], all matched to asset N-1."""
    return TrustEngine(
        network or OneAssetNetwork(gis_date),
        [o for o, _ in pairs],
        [match(o, y) for o, y in pairs],
        sources,
        CFG,
        NOW,
        verified=verified,
    )


# ---------------------------------------------------------------- pure functions


def test_R014_gis_prior_fresh_three_years_and_very_old():
    # p0 = 0.5 + 0.4 * exp(-age_days / 1095)
    assert gis_prior(TODAY, NOW, CFG) == (0.9, False)  # age 0 -> 0.5 + 0.4
    three_years = (NOW - timedelta(days=1095)).date().isoformat()
    assert gis_prior(three_years, NOW, CFG)[0] == pytest.approx(0.5 + 0.4 * math.exp(-1))  # 0.647
    assert gis_prior("1980-01-01", NOW, CFG)[0] == pytest.approx(0.5, abs=1e-4)


def test_R014_gis_prior_date_unknown_is_point_six_and_flagged():
    assert gis_prior(None, NOW, CFG) == (0.6, True)
    assert gis_prior("", NOW, CFG) == (0.6, True)


def test_R014_evidence_weight_is_logit_times_decay_times_confidence():
    # work_order: r = 7.5 / 10 = 0.75, logit = ln 3 = 1.0986; H = 730 d; 20 days old; q = 0.86
    # w = 1.0986 * exp(-20 / 730) * 0.86 = 1.0986 * 0.97298 * 0.86 = 0.9193
    o = obs("O1", "work_order", "position", days_ago=20, q=0.86)
    w = evidence_weight(o, SOURCES["work_order"], NOW, CFG)
    assert w == pytest.approx(math.log(3) * math.exp(-20 / 730) * 0.86)
    assert w == pytest.approx(0.9193, abs=1e-4)


def test_R014_evidence_weight_is_clipped_at_weight_max():
    # r = 99 / 100 -> logit 4.595 -> clipped to 3.0
    strong = Source(id="s", kind="k", label="s", prior=0.9, alpha=99, beta=1, half_life_days=730)
    assert evidence_weight(obs("O1", "s", "exists"), strong, NOW, CFG) == pytest.approx(3.0)


def test_R014_weight_floor_mapillary_after_five_desk_rejects_has_weight_zero():
    # Mapillary alpha 6, beta 4 + 5 * 0.5 = 6.5 -> r = 6 / 12.5 = 0.48 -> logit -0.080 -> clip to 0
    mapillary = SOURCES["mapillary"].model_copy(update={"alpha": 6.0, "beta": 6.5})
    assert mapillary.mean == pytest.approx(0.48)
    o = obs("O1", "mapillary", "exists")
    assert evidence_weight(o, mapillary, NOW, CFG) == 0.0
    # citizen reports start at r = 0.40: weight 0 from the start, never negative
    assert evidence_weight(obs("O2", "citizen", "exists"), SOURCES["citizen"], NOW, CFG) == 0.0


def test_R014_weight_floor_supporting_observation_from_weak_source_changes_nothing():
    weak = {**SOURCES, "mapillary": SOURCES["mapillary"].model_copy(update={"alpha": 6.0, "beta": 6.5})}
    o = obs("O1", "mapillary", "exists")
    without = engine("2019-03-11", []).trust_for(["N-1"])["N-1"]
    with_obs = engine("2019-03-11", [(o, +1)], sources=weak)
    t = with_obs.trust_for(["N-1"])["N-1"]
    assert t.score == without.score
    assert with_obs.claim_trust("N-1", "exists") == engine("2019-03-11", []).claim_trust("N-1", "exists")
    line = next(ln for ln in t.explanation if ln.obs_id == "O1")
    assert line.effect_points == 0.0
    assert t.coverage == 1  # it is still a look at the asset inside the window


def test_R014_fuse_is_sigmoid_of_logit_prior_plus_signed_weights():
    assert fuse(0.9, []) == pytest.approx(0.9)
    assert fuse(0.9, [-logit(0.9)]) == 0.5
    assert fuse(0.6, [1.0, -0.25]) == pytest.approx(sigmoid(logit(0.6) + 0.75))


# ---------------------------------------------------------------- pinned cases (trust-model skill)


def test_R014_pin1_fresh_gis_plus_field_crew_contradiction_today_is_exactly_50_and_red():
    # p0 = 0.9 (edited today) -> logit 2.1972; field_crew r = 0.9 -> w = 2.1972 * exp(0) * 1
    # L = 2.1972 - 2.1972 = 0 -> T_exists = 100 * sigmoid(0) = 50.0 -> red (boundary is inclusive)
    e = engine(TODAY, [(obs("O1", "field_crew", "absent"), -1)])
    assert e.claim_trust("N-1", "exists") == 50.0
    t = e.trust_for(["N-1"])["N-1"]
    # asset T = 0.4 * 50 + (0.3 + 0.2 + 0.1) * 90 = 74: amber by score, red by the exists rule
    assert t.score == pytest.approx(74.0)
    assert t.band == "red"
    assert t.coverage == 1


def test_R014_low_claim_without_contradicting_evidence_is_not_red():
    # very old GIS: p0 = 0.5 + 0.4 * exp(-16000 / 1095) = 0.5000002 -> T = 50.0 on every claim;
    # a supporting osm observation gives coverage but no contradiction -> amber (50.0 >= 50), not red
    e = engine("1983-01-01", [(obs("O1", "osm", "position"), +1)])
    t = e.trust_for(["N-1"])["N-1"]
    assert round(e.claim_trust("N-1", "exists"), 1) == 50.0
    assert t.band == "amber"


def test_R014_connectivity_contradiction_also_turns_red():
    # p0 0.9, smart_meter r 0.8 -> w = logit(0.8) = 1.3863 twice (two meters, two lineages)
    # L = 2.1972 - 2.7726 = -0.5754 -> T_connectivity = 36.0 <= 50 -> red; score 0.3*36 + 0.7*90 = 73.8
    pairs = [(obs("O1", "smart_meter", "connectivity", lineage="M-1"), -1)]
    pairs.append((obs("O2", "smart_meter", "connectivity", lineage="M-2"), -1))
    e = engine(TODAY, pairs)
    assert e.claim_trust("N-1", "connectivity") == pytest.approx(100 * sigmoid(logit(0.9) - 2 * logit(0.8)))
    t = e.trust_for(["N-1"])["N-1"]
    assert t.score == pytest.approx(73.8, abs=0.05)
    assert t.band == "red"
    assert t.coverage == 2


def test_R014_bands_green_amber_red_by_score():
    # green: fresh GIS (90) + field crew support -> every claim >= 90
    green = engine(TODAY, [(obs("O1", "field_crew", "exists"), +1)]).trust_for(["N-1"])["N-1"]
    assert green.band == "green" and green.score >= 80
    # amber: 2019 GIS (p0 0.5309 -> 53.1 on every claim) + weak support on attribute
    amber = engine("2019-03-11", [(obs("O1", "osm", "attribute"), +1)]).trust_for(["N-1"])["N-1"]
    assert amber.band == "amber" and 50 <= amber.score < 80
    # red by score: 2019 GIS, position and attribute contradicted by a field crew (no exists/connectivity
    # contradiction): T_pos = T_attr = 100 * sigmoid(0.1237 - 2.1972) = 11.2
    # T = 0.7 * 53.09 + 0.3 * 11.2 = 40.5 < 50
    pairs = [(obs("O1", "field_crew", "position"), -1), (obs("O2", "field_crew", "attribute"), -1)]
    red = engine("2019-03-11", pairs).trust_for(["N-1"])["N-1"]
    assert red.score == pytest.approx(40.5, abs=0.1)
    assert red.band == "red"


def test_R014_pin2_no_evidence_within_365_days_is_grey_regardless_of_score():
    # fresh GIS scores 90 but nobody looked: grey
    t = engine(TODAY, []).trust_for(["N-1"])["N-1"]
    assert t.score == pytest.approx(90.0)
    assert (t.band, t.coverage) == ("grey", 0)
    # evidence older than the window still moves the score but gives no coverage: grey
    old = engine(TODAY, [(obs("O1", "pif", "exists", days_ago=366), +1)]).trust_for(["N-1"])["N-1"]
    assert old.score > 90.0
    assert (old.band, old.coverage) == ("grey", 0)
    # day 365 is still inside the window
    edge = engine(TODAY, [(obs("O1", "pif", "exists", days_ago=365), +1)]).trust_for(["N-1"])["N-1"]
    assert edge.coverage == 1 and edge.band != "grey"


def test_R014_pin3_atr_and_pif_of_one_project_count_once_with_max_weight():
    # same lineage PRJ-7, both contradict the position today:
    # pif w = logit(0.85) = 1.7346, atr w = logit(0.65) = 0.6190 -> only 1.7346 is fused
    # T_position = 100 * sigmoid(logit(0.9) - 1.7346) = 100 * sigmoid(0.4626) = 61.4
    atr = obs("O-ATR", "atr", "position", lineage="PRJ-7")
    pif = obs("O-PIF", "pif", "position", lineage="PRJ-7")
    e = engine(TODAY, [(atr, -1), (pif, -1)])
    expected = 100 * sigmoid(logit(0.9) - logit(0.85))
    assert e.claim_trust("N-1", "position") == pytest.approx(expected)
    assert expected == pytest.approx(61.4, abs=0.05)
    t = e.trust_for(["N-1"])["N-1"]
    assert t.coverage == 1
    lines = {ln.obs_id: ln for ln in t.explanation if ln.obs_id}
    assert lines["O-ATR"].effect_points == 0.0 and "counted once" in lines["O-ATR"].text
    assert lines["O-PIF"].effect_points < 0
    # different lineages: both count
    two = engine(TODAY, [(obs("A", "atr", "position", lineage="P1"), -1), (pif, -1)])
    assert two.claim_trust("N-1", "position") == pytest.approx(
        100 * sigmoid(logit(0.9) - logit(0.85) - logit(0.65))
    )
    assert two.trust_for(["N-1"])["N-1"].coverage == 2


def test_R014_same_lineage_on_different_claims_is_not_deduplicated():
    a = obs("O1", "pif", "position", lineage="PRJ-7")
    b = obs("O2", "pif", "attribute", lineage="PRJ-7")
    e = engine(TODAY, [(a, -1), (b, -1)])
    assert e.claim_trust("N-1", "position") == pytest.approx(e.claim_trust("N-1", "attribute"))
    assert e.claim_trust("N-1", "position") < 90
    assert e.trust_for(["N-1"])["N-1"].coverage == 1


def demo_pairs(status: str = "active"):
    wo = obs("OBS-77", "work_order", "position", days_ago=20, lineage="WO-2291", status=status)
    atr = obs("OBS-81", "atr", "position", days_ago=60, lineage="ATR-5530", status=status)
    return [(wo, -1), (atr, -1)]


def test_R014_pin7_demo_2019_cable_work_order_and_atr_contradict_position():
    # GIS 2019-03-11 -> age 2805 d -> p0 = 0.5 + 0.4 * exp(-2805 / 1095) = 0.53087 -> logit 0.1237
    # work order: ln 3 * exp(-20 / 730) = 1.0689
    # ATR: logit(0.65) * exp(-60 / 365) = 0.6190 * 0.8484 = 0.5252
    # L = 0.1237 - 1.0689 - 0.5252 = -1.4704 -> T_position = 100 * sigmoid(-1.4704) = 18.7
    e = engine("2019-03-11", demo_pairs())
    p0 = 0.5 + 0.4 * math.exp(-2805 / 1095)
    w = math.log(3) * math.exp(-20 / 730) + logit(0.65) * math.exp(-60 / 365)
    assert e.claim_trust("N-1", "position") == pytest.approx(100 * sigmoid(logit(p0) - w))
    assert e.claim_trust("N-1", "position") == pytest.approx(18.7, abs=0.05)
    # the other claims keep the prior: T = 0.8 * 53.09 + 0.2 * 18.69 = 46.2
    t = e.trust_for(["N-1"])["N-1"]
    assert t.score == pytest.approx(46.2, abs=0.05)
    assert t.band == "red"  # by score (< 50); coverage 2
    assert t.coverage == 2


def test_R014_pin7_after_approve_position_trust_rises_above_80():
    # approve now: p0 := 0.90 (logit 2.1972), observations accepted -> y = +1 even if the match says -1
    # L = 2.1972 + 1.0689 + 0.5252 = 3.7913 -> T_position = 97.8
    e = engine("2019-03-11", demo_pairs("accepted"), verified={("N-1", "position"): NOW.isoformat()})
    w = math.log(3) * math.exp(-20 / 730) + logit(0.65) * math.exp(-60 / 365)
    assert e.claim_trust("N-1", "position") == pytest.approx(100 * sigmoid(logit(0.9) + w))
    assert e.claim_trust("N-1", "position") > 80
    t = e.trust_for(["N-1"])["N-1"]
    # Only position is verified; the other claims retain the 2019 GIS prior.
    prior = 100 * gis_prior("2019-03-11", NOW, CFG)[0]
    for claim in ("exists", "connectivity", "attribute"):
        assert e.claim_trust("N-1", claim) == pytest.approx(prior)
    assert t.score == pytest.approx(62.0, abs=0.05)
    assert t.band == "amber"
    assert t.last_verified == NOW.isoformat()
    assert all(ln.effect_points >= 0 for ln in t.explanation)


def test_R014_verified_prior_ages_from_the_decision_time():
    # verified 1095 days ago: p0 = 0.5 + (0.9 - 0.5) * exp(-1) = 0.6472, not the 2019 GIS date
    ts = (NOW - timedelta(days=1095)).isoformat()
    e = engine("2010-01-01", [], verified={("N-1", "exists"): ts})
    assert e.claim_trust("N-1", "exists") == pytest.approx(100 * (0.5 + 0.4 * math.exp(-1)))
    t = e.trust_for(["N-1"])["N-1"]
    assert t.last_verified == ts
    assert any("Verified" in ln.text for ln in t.explanation)


def test_R014_date_unknown_prior_and_explanation_line():
    e = engine(None, [(obs("O1", "osm", "exists"), +1)])
    # no evidence on position -> prior only: 100 * 0.6
    assert e.claim_trust("N-1", "position") == pytest.approx(60.0)
    t = e.trust_for(["N-1"])["N-1"]
    assert any("date unknown" in ln.text for ln in t.explanation)
    dated = engine("2019-03-11", []).trust_for(["N-1"])["N-1"]
    assert [ln.text for ln in dated.explanation] == ["GIS record last edited 2019-03-11"]


def test_R014_refuted_observations_change_nothing():
    base = engine("2019-03-11", []).trust_for(["N-1"])["N-1"]
    t = engine("2019-03-11", demo_pairs("refuted")).trust_for(["N-1"])["N-1"]
    assert t == base
    assert (t.coverage, t.band) == (0, "grey")
    assert all(ln.obs_id is None for ln in t.explanation)


def test_R014_undecidable_and_unmatched_matches_do_not_affect_trust():
    o1, o2 = obs("O1", "field_crew", "exists"), obs("O2", "field_crew", "exists")
    matches = [FakeMatch("O1", "N-1", "exists", 0), FakeMatch("O2", None, "exists", -1)]
    e = TrustEngine(OneAssetNetwork("2019-03-11"), [o1, o2], matches, SOURCES, CFG, NOW)
    trust = e.trust_for(["N-1"])["N-1"]
    assert trust.score == engine("2019-03-11", []).trust_for(["N-1"])["N-1"].score
    assert trust.coverage == 1
    assert trust.band == "amber"


def test_R014_asset_score_is_the_claim_weighted_sum():
    # fresh GIS; pif supports exists (w 1.7346), smart meter contradicts connectivity (w 1.3863)
    # T_exists = sigmoid(2.1972 + 1.7346) = 98.08; T_conn = sigmoid(2.1972 - 1.3863) = 69.23
    # T = 0.4 * 98.08 + 0.3 * 69.23 + 0.2 * 90 + 0.1 * 90 = 87.0
    pairs = [(obs("O1", "pif", "exists"), +1), (obs("O2", "smart_meter", "connectivity"), -1)]
    e = engine(TODAY, pairs)
    t_exists = 100 * sigmoid(logit(0.9) + logit(0.85))
    t_conn = 100 * sigmoid(logit(0.9) - logit(0.8))
    t = e.trust_for(["N-1"])["N-1"]
    assert t.score == pytest.approx(0.4 * t_exists + 0.3 * t_conn + 0.3 * 90, abs=0.05)
    assert t.score == pytest.approx(87.0, abs=0.05)
    assert t.band == "green"  # connectivity 69.2 > 50: the red rule does not fire


def test_R014_explanation_lines_text_and_leave_one_out_effect():
    e = engine("2019-03-11", demo_pairs())
    t = e.trust_for(["N-1"])["N-1"]
    lines = {ln.obs_id: ln for ln in t.explanation}
    assert lines["OBS-77"].text == "Work order WO-2291 contradicts the position"
    assert lines["OBS-77"].source_id == "work_order"
    assert lines["OBS-81"].text == "ATR ATR-5530 contradicts the position"
    assert lines[None].text == "GIS record last edited 2019-03-11" and lines[None].effect_points == 0.0
    # effect = score with everything - score without that observation (claim weight of position = 0.2)
    # without the work order: T_position = 100 * sigmoid(0.1237 - 0.5252) = 40.09
    # -> effect = 0.2 * (18.69 - 40.09) = -4.3
    p0 = 0.5 + 0.4 * math.exp(-2805 / 1095)
    w_wo, w_atr = math.log(3) * math.exp(-20 / 730), logit(0.65) * math.exp(-60 / 365)
    both = sigmoid(logit(p0) - w_wo - w_atr)
    assert lines["OBS-77"].effect_points == pytest.approx(20 * (both - sigmoid(logit(p0) - w_atr)), abs=0.05)
    assert lines["OBS-77"].effect_points == pytest.approx(-4.3, abs=0.05)
    assert lines["OBS-81"].effect_points == pytest.approx(20 * (both - sigmoid(logit(p0) - w_wo)), abs=0.05)
    # strongest effect first, the GIS prior line last
    assert [ln.obs_id for ln in t.explanation] == ["OBS-77", "OBS-81", None]


def test_R014_engine_is_a_trust_provider_and_skips_unknown_assets():
    e = engine(TODAY, [])
    assert isinstance(e, TrustProvider)
    assert list(e.trust_for(["N-1", "nope"])) == ["N-1"]


def test_R014_zero_weight_contradiction_still_sets_red_boundary():
    e = engine("1900-01-01", [(obs("ZERO", "citizen", "exists"), -1)])
    trust = e.trust_for(["N-1"])["N-1"]
    assert round(e.claim_trust("N-1", "exists"), 1) == 50.0
    assert trust.coverage == 1
    assert trust.band == "red"


def test_R014_naive_now_is_utc_for_aware_observation():
    o = obs("TZ", "pif", "exists", days_ago=1)
    naive_now = NOW.astimezone(UTC).replace(tzinfo=None)
    assert evidence_weight(o, SOURCES["pif"], naive_now, CFG) == pytest.approx(
        evidence_weight(o, SOURCES["pif"], NOW, CFG)
    )


def test_R014_leave_one_out_reselects_lineage_winner():
    atr = obs("ATR", "atr", "position", lineage="same")
    pif = obs("PIF", "pif", "position", lineage="same")
    both = engine(TODAY, [(atr, -1), (pif, -1)])
    without = engine(TODAY, [(atr, -1)])
    lines = {line.obs_id: line for line in both.trust_for(["N-1"])["N-1"].explanation}
    effect = CFG.claim_weights["position"] * (
        both.claim_trust("N-1", "position") - without.claim_trust("N-1", "position")
    )
    assert lines["PIF"].effect_points == pytest.approx(round(effect, 1))
    assert lines["ATR"].effect_points == 0


def test_R014_undecidable_same_lineage_does_not_suppress_signed_evidence():
    undecided = obs("UNKNOWN", "field_crew", "exists", lineage="same")
    signed = obs("SIGNED", "atr", "exists", lineage="same")
    both = engine(TODAY, [(undecided, 0), (signed, -1)])
    assert both.claim_trust("N-1", "exists") == engine(TODAY, [(signed, -1)]).claim_trust("N-1", "exists")
    trust = both.trust_for(["N-1"])["N-1"]
    assert trust.coverage == 1
    assert next(line for line in trust.explanation if line.obs_id == "UNKNOWN").effect_points == 0


def test_R014_verification_dates_are_independent_per_claim():
    older = (NOW - timedelta(days=1095)).isoformat()
    e = engine(
        "2010-01-01",
        [],
        verified={
            ("N-1", "exists"): older,
            ("N-1", "position"): NOW.isoformat(),
        },
    )
    assert e.claim_trust("N-1", "exists") == pytest.approx(100 * (0.5 + 0.4 * math.exp(-1)))
    assert e.claim_trust("N-1", "position") == pytest.approx(90)
    assert e.claim_trust("N-1", "connectivity") == pytest.approx(100 * gis_prior("2010-01-01", NOW, CFG)[0])
    assert e.trust_for(["N-1"])["N-1"].last_verified == NOW.isoformat()


def test_R014_naive_observation_is_utc_with_aware_now():
    aware = obs("TZ", "pif", "exists", days_ago=1)
    timestamp = datetime.fromisoformat(aware.observed_at).astimezone(UTC).replace(tzinfo=None)
    naive = aware.model_copy(update={"observed_at": timestamp.isoformat()})
    assert evidence_weight(naive, SOURCES["pif"], NOW, CFG) == pytest.approx(
        evidence_weight(aware, SOURCES["pif"], NOW, CFG)
    )
