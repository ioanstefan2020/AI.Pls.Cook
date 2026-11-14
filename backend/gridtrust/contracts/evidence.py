"""Evidence (silver) contracts, config loaders and the TrustProvider protocol.

Shapes: docs/CONTRACTS.md section 2. Trust maths: docs/ref/MASTER-PLAN.md section 8 as amended by 8.1.
Source priors live in config/sources.yaml, weights and thresholds in config/trust.yaml (never in code).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator
from shapely import from_geojson
from shapely.errors import GEOSException

Claim = Literal["exists", "absent", "position", "attribute", "connectivity"]
ObservationStatus = Literal["active", "accepted", "refuted"]
DiscrepancyKind = Literal[
    "missing_in_gis",
    "ghost_in_gis",
    "moved",
    "attribute_mismatch",
    "connectivity_mismatch",
    "stale",
]
Lane = Literal["batch", "desk", "field"]
DiscrepancyStatus = Literal["open", "approved", "rejected", "field_check", "auto_candidate"]
Outcome = Literal["approve", "reject", "field_check"]
Method = Literal["desk", "field"]
Role = Literal["viewer", "reviewer", "field"]
Band = Literal["green", "amber", "red", "grey"]

DECIDING_ROLES: frozenset[str] = frozenset({"reviewer", "field"})
GENESIS_HASH = "0" * 64

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


class Source(BaseModel):
    id: str
    kind: str
    label: str
    synthetic: bool = True
    prior: float = Field(gt=0, lt=1)
    alpha: float = Field(default=0, ge=0)
    beta: float = Field(default=0, ge=0)
    half_life_days: float = Field(gt=0)
    position_sigma_m: float | None = None  # None = the source says nothing about position
    lineage_rule: str | None = None

    @model_validator(mode="after")
    def _default_pseudo_counts(self) -> Source:
        # alpha0 = 10 * prior, beta0 = 10 * (1 - prior) unless both are given
        if self.alpha == 0 and self.beta == 0:
            self.alpha = round(10 * self.prior, 6)
            self.beta = round(10 * (1 - self.prior), 6)
        return self

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)


class RawRef(BaseModel):
    uri: str
    page: int | None = None
    snippet: str | None = None
    photo: str | None = None


class Observation(BaseModel):
    id: str | None = None  # assigned by the lake on ingest
    source_id: str
    lineage_id: str | None = None  # None = its own lineage (the lake uses the observation id)
    observed_at: str
    ingested_at: str | None = None
    target_asset_id: str | None = None
    geom: dict[str, Any] | None = None  # GeoJSON, EPSG:4326
    claim: Claim
    value: dict[str, Any] = Field(default_factory=dict)
    extractor_confidence: float = Field(default=1.0, ge=0, le=1)
    position_sigma_m: float | None = Field(default=None, gt=0)  # overrides the source's value
    status: ObservationStatus = "active"
    raw_ref: RawRef

    @field_validator("observed_at", "ingested_at")
    @classmethod
    def _valid_timestamp(cls, value: str | None) -> str | None:
        if value is None:
            return None
        timestamp = datetime.fromisoformat(value)
        # Normalize ISO variants (e.g. week dates) into the format PostgreSQL accepts.
        return timestamp.date().isoformat() if len(value) <= 10 else timestamp.isoformat()

    @field_validator("geom")
    @classmethod
    def _valid_geometry(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return None
        if not isinstance(value.get("type"), str) or value["type"] not in {
            "Point",
            "MultiPoint",
            "LineString",
            "MultiLineString",
            "Polygon",
            "MultiPolygon",
            "GeometryCollection",
        }:
            raise ValueError("geom must be a GeoJSON geometry")
        try:
            geometry = from_geojson(json.dumps(value, allow_nan=False))
        except (GEOSException, TypeError, ValueError) as exc:
            raise ValueError("geom must be a valid GeoJSON geometry") from exc
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError("geom must be a nonempty valid GeoJSON geometry")
        return value


class Discrepancy(BaseModel):
    id: str
    kind: DiscrepancyKind
    asset_id: str | None = None
    zone_id: str | None = None
    proposed_change: dict[str, Any] | None = None  # GeoJSON Feature with properties.diff
    supporting: list[str] = Field(default_factory=list)
    contradicting: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    lane: Lane
    status: DiscrepancyStatus = "open"
    impact_clients: int = 0


class Decision(BaseModel):
    id: str
    discrepancy_id: str
    actor: str
    role: Role
    outcome: Outcome
    method: Method = "desk"
    note: str = ""
    ts: str
    prev_hash: str = GENESIS_HASH
    hash: str = ""


class ExplanationLine(BaseModel):
    obs_id: str | None = None
    source_id: str | None = None
    effect_points: float = 0.0
    text: str


class AssetTrust(BaseModel):
    asset_id: str
    score: float = Field(ge=0, le=100)
    band: Band
    coverage: int = 0
    last_verified: str | None = None
    explanation: list[ExplanationLine] = Field(default_factory=list)


def decision_hash(decision: Decision | dict[str, Any]) -> str:
    """sha256(prev_hash + canonical JSON of every field except `hash`), hex. MASTER-PLAN 8.1 item 5."""
    d = decision.model_dump() if isinstance(decision, Decision) else dict(decision)
    prev = d.get("prev_hash") or GENESIS_HASH
    body = {k: v for k, v in d.items() if k != "hash"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((prev + canonical).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- config


class TrustConfig(BaseModel):
    prior_base: float = 0.5
    prior_gain: float = 0.4
    prior_decay_days: float = 1095
    prior_unknown_date: float = 0.6
    prior_missing_in_gis: float = 0.6
    prior_verified: float = 0.9
    pseudo_count: float = 10
    weight_min: float = 0.0
    weight_max: float = 3.0
    claim_weights: dict[str, float]
    band_green_min: float = 80
    band_red_max: float = 50
    coverage_window_days: int = 365
    stale_days: int = 1825
    min_move_m: float = 1.0
    sigma_factor: float = 2.0
    criticality: dict[str, float]
    batch_min_conf: float = 0.9
    batch_min_lineages: int = 2
    field_max_conf: float = 0.5
    strong_weight: float = 1.0
    learn_desk: float = 0.5
    learn_field: float = 1.0
    credible_interval: float = 0.9

    @model_validator(mode="after")
    def _claim_weights_sum_to_one(self) -> TrustConfig:
        total = sum(self.claim_weights.values())
        if abs(total - 1.0) > 1e-9:
            raise ValueError(f"claim_weights must sum to 1, got {total}")
        return self


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache(maxsize=8)
def load_sources(path: str | None = None) -> dict[str, Source]:
    """Source registry from config/sources.yaml, keyed by id (fresh priors, nothing learned yet)."""
    data = _read_yaml(Path(path) if path else CONFIG_DIR / "sources.yaml")
    sources = [Source(**row) for row in data["sources"]]
    by_id = {s.id: s for s in sources}
    if len(by_id) != len(sources):
        raise ValueError("duplicate source id in sources.yaml")
    return by_id


@lru_cache(maxsize=8)
def load_trust_config(path: str | None = None) -> TrustConfig:
    return TrustConfig(**_read_yaml(Path(path) if path else CONFIG_DIR / "trust.yaml"))


# ---------------------------------------------------------------- protocols


@runtime_checkable
class TrustProvider(Protocol):
    def trust_for(self, asset_ids: list[str]) -> dict[str, AssetTrust]: ...

    # {zone_id: {"trust", "coverage", "band", "weakest_asset_id"}}
    def zone_trust(self, zone_ids: list[str] | None = None) -> dict[str, dict[str, Any]]: ...


@runtime_checkable
class SourceAdapter(Protocol):
    source: Source

    def read(self, bronze_path: str) -> Iterable[Observation]: ...


class FakeTrustProvider:
    """Constant stand-in until the real engine lands (T-22): score 70, amber, coverage 1."""

    SCORE = 70.0
    BAND: Band = "amber"
    COVERAGE = 1

    def trust_for(self, asset_ids: list[str]) -> dict[str, AssetTrust]:
        return {
            a: AssetTrust(asset_id=a, score=self.SCORE, band=self.BAND, coverage=self.COVERAGE)
            for a in asset_ids
        }

    def zone_trust(self, zone_ids: list[str] | None = None) -> dict[str, dict[str, Any]]:
        return {
            z: {"trust": self.SCORE, "coverage": self.COVERAGE, "band": self.BAND, "weakest_asset_id": None}
            for z in (zone_ids or [])
        }


_provider: TrustProvider = FakeTrustProvider()


def get_trust_provider() -> TrustProvider:
    """The provider the API routes call. The engine replaces the fake with set_trust_provider()."""
    return _provider


def set_trust_provider(provider: TrustProvider) -> None:
    global _provider
    _provider = provider
