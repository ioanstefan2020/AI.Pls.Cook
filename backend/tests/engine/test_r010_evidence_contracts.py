"""R-010: evidence contracts and source registry with priors, half-life, sigma, lineage and synthetic flag."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from gridtrust.contracts.evidence import (
    GENESIS_HASH,
    AssetTrust,
    Decision,
    Discrepancy,
    FakeTrustProvider,
    Observation,
    Source,
    SourceAdapter,
    TrustProvider,
    decision_hash,
    get_trust_provider,
    load_sources,
    load_trust_config,
)

# The examples of docs/CONTRACTS.md section 2, verbatim.
SOURCE = {
    "id": "work_order",
    "kind": "work_order",
    "label": "Closed work orders (WFM)",
    "synthetic": True,
    "prior": 0.75,
    "alpha": 7.5,
    "beta": 2.5,
    "half_life_days": 730,
    "position_sigma_m": 30,
}
OBS = {
    "id": "OBS-77",
    "source_id": "work_order",
    "lineage_id": "WO-2291",
    "observed_at": "2026-10-25T10:00:00+03:00",
    "ingested_at": "2026-11-14T20:00:00+02:00",
    "target_asset_id": "E-0451",
    "geom": {
        "type": "LineString",
        "coordinates": [[26.1021, 44.4305], [26.1026, 44.4312], [26.1030, 44.4311]],
    },
    "claim": "position",
    "value": {"route": "proposed"},
    "extractor_confidence": 0.86,
    "raw_ref": {
        "uri": "data/fixtures/mini/docs/WO-2291.txt",
        "page": 1,
        "snippet": "cablu LES mutat pe partea dreapta a sensului giratoriu",
        "photo": None,
    },
}
DISC = {
    "id": "D-0007",
    "kind": "moved",
    "asset_id": "E-0451",
    "zone_id": "Z-N-PT-0012",
    "proposed_change": {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [[26.1021, 44.4305]]},
        "properties": {"diff": {"geom": "rerouted", "max_offset_m": 14.2}},
    },
    "supporting": ["OBS-77", "OBS-81"],
    "contradicting": [],
    "confidence": 0.82,
    "lane": "desk",
    "status": "open",
    "impact_clients": 37,
}
DEC = {
    "id": "DEC-0003",
    "discrepancy_id": "D-0007",
    "actor": "ana",
    "role": "reviewer",
    "outcome": "approve",
    "method": "desk",
    "note": "matches PIF",
    "ts": "2026-11-15T10:12:00+02:00",
    "prev_hash": "9f1c",
    "hash": "a83b",
}
TRUST = {
    "asset_id": "E-0451",
    "score": 41.0,
    "band": "red",
    "coverage": 3,
    "last_verified": "2026-10-25",
    "explanation": [
        {
            "obs_id": "OBS-77",
            "source_id": "work_order",
            "effect_points": -18.5,
            "text": "Work order WO-2291 says the cable was moved",
        }
    ],
}


@pytest.mark.parametrize(
    ("model", "example"),
    [(Source, SOURCE), (Observation, OBS), (Discrepancy, DISC), (Decision, DEC), (AssetTrust, TRUST)],
)
def test_R010_contract_examples_round_trip(model, example):
    dumped = json.loads(model(**example).model_dump_json())
    for key, value in example.items():
        assert dumped[key] == value, key


def test_R010_observation_new_fields_are_optional_and_additive():
    obs = Observation(**OBS)
    assert obs.position_sigma_m is None and obs.status == "active"
    assert Observation(**OBS, position_sigma_m=3.0, status="refuted").position_sigma_m == 3.0


def test_R010_observation_rejects_bad_claim_and_confidence():
    with pytest.raises(ValidationError):
        Observation(**{**OBS, "claim": "colour"})
    with pytest.raises(ValidationError):
        Observation(**{**OBS, "extractor_confidence": 1.4})
    with pytest.raises(ValidationError):
        Observation(**{k: v for k, v in OBS.items() if k != "raw_ref"})


def test_R010_posted_observation_needs_no_id():
    body = {k: v for k, v in OBS.items() if k not in ("id", "ingested_at")}
    assert Observation(**body).id is None


def test_R010_source_registry_has_priors_half_life_sigma_lineage_synthetic():
    sources = load_sources()
    expected = {
        "field_crew": (0.90, 730, 5),
        "pif": (0.85, 1825, 2),
        "work_order": (0.75, 730, 30),
        "smart_meter": (0.80, 180, None),
        "imagery_check": (0.80, 730, 3),
        "outage_inference": (0.70, 90, None),
        "atr": (0.65, 365, 2),
        "mapillary": (0.60, 1095, 8),
        "osm": (0.55, 1825, 10),
        "citizen": (0.40, 180, 20),
        "imagery_detection": (0.82, 730, 3),
    }
    assert set(sources) == set(expected)
    for sid, (prior, half_life, sigma) in expected.items():
        s = sources[sid]
        assert (s.prior, s.half_life_days, s.position_sigma_m) == (prior, half_life, sigma), sid
        assert s.alpha == pytest.approx(10 * prior) and s.beta == pytest.approx(10 * (1 - prior)), sid
        assert s.mean == pytest.approx(prior), sid
        assert s.lineage_rule and isinstance(s.synthetic, bool), sid
    assert sources["osm"].synthetic is False and sources["work_order"].synthetic is True


def test_R010_trust_config_matches_master_plan_section_8():
    cfg = load_trust_config()
    assert cfg.claim_weights == {"exists": 0.4, "connectivity": 0.3, "position": 0.2, "attribute": 0.1}
    assert (cfg.prior_base, cfg.prior_gain, cfg.prior_decay_days, cfg.prior_unknown_date) == (
        0.5,
        0.4,
        1095,
        0.6,
    )
    assert (cfg.weight_min, cfg.weight_max) == (0.0, 3.0)  # 8.1 item 1: never negative
    assert (cfg.band_green_min, cfg.band_red_max, cfg.coverage_window_days) == (80, 50, 365)
    assert (cfg.learn_desk, cfg.learn_field, cfg.batch_min_conf, cfg.field_max_conf) == (0.5, 1.0, 0.9, 0.5)
    assert cfg.criticality["transformer_post"] == 5 and cfg.criticality["mv_edge"] == 3
    assert cfg.criticality["lv_edge"] == 2 and cfg.criticality["pole"] == 1


def test_R010_decision_hash_chains_and_detects_tampering():
    first = Decision(**{**DEC, "prev_hash": GENESIS_HASH, "hash": ""})
    first.hash = decision_hash(first)
    assert len(first.hash) == 64 and first.hash == decision_hash(first)  # hash field itself is excluded
    second = Decision(**{**DEC, "id": "DEC-0004", "prev_hash": first.hash, "hash": ""})
    assert decision_hash(second) != first.hash
    tampered = first.model_copy(update={"outcome": "reject"})
    assert decision_hash(tampered) != first.hash


def test_R010_fake_trust_provider_is_constant_amber_70():
    provider = get_trust_provider()
    assert isinstance(provider, TrustProvider) and isinstance(provider, FakeTrustProvider)
    trust = provider.trust_for(["E-0451", "N-PT-0012"])
    assert {t.score for t in trust.values()} == {70.0}
    assert {t.band for t in trust.values()} == {"amber"} and trust["E-0451"].coverage == 1
    zones = provider.zone_trust(["Z-N-PT-0012"])
    assert zones["Z-N-PT-0012"] == {"trust": 70.0, "coverage": 1, "band": "amber", "weakest_asset_id": None}


def test_R010_source_adapter_protocol_is_checkable():
    class Adapter:
        source = load_sources()["work_order"]

        def read(self, bronze_path: str):
            yield Observation(**OBS)

    assert isinstance(Adapter(), SourceAdapter)
    assert next(iter(Adapter().read("x"))).source_id in load_sources()


def test_R010_fixture_documents_exist_for_the_contract_example():
    assert (Path(__file__).resolve().parents[3] / OBS["raw_ref"]["uri"]).exists()


@pytest.mark.parametrize("field", ["observed_at", "ingested_at"])
@pytest.mark.parametrize("value", ["not-a-date", "", "2026-02-30T12:00:00Z"])
def test_R010_observation_rejects_invalid_timestamps(field, value):
    with pytest.raises(ValidationError):
        Observation(**{**OBS, field: value})


@pytest.mark.parametrize(
    "geom",
    [
        {"type": "invalid"},
        {"type": []},
        {"type": "Point"},
        {"type": "Point", "coordinates": [26]},
        {"type": "Point", "coordinates": [float("nan"), 44]},
        {"type": "LineString", "coordinates": [[26, 44]]},
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [26, 44]}},
    ],
)
def test_R010_observation_rejects_invalid_geometry(geom):
    with pytest.raises(ValidationError):
        Observation(**{**OBS, "geom": geom})


def test_R010_observation_preserves_date_only_and_optional_geometry():
    observation = Observation(**{**OBS, "observed_at": "2026-11-14", "ingested_at": None, "geom": None})
    assert observation.observed_at == "2026-11-14"
    assert observation.ingested_at is None and observation.geom is None


@pytest.mark.parametrize("update", [{"observed_at": "not-a-date"}, {"geom": {"type": "invalid"}}])
def test_R010_api_returns_422_for_invalid_observation_before_persistence(update):
    from fastapi import HTTPException

    from gridtrust.api.engine import _parse

    with pytest.raises(HTTPException) as exc:
        _parse([{**OBS, **update}])
    assert exc.value.status_code == 422


def test_R010_observation_normalizes_iso_week_dates_for_sql():
    observation = Observation(**{**OBS, "observed_at": "2026-W46-6T12:00:00Z"})
    assert observation.observed_at == "2026-11-14T12:00:00+00:00"
