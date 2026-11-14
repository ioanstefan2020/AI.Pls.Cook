"""Evidence contracts and models fallback (contracts/evidence.py).

Source of truth: docs/CONTRACTS.md section 2 and docs/TEAM-UPDATE.md (D-38).
Imports from gridtrust.contracts.evidence when available, otherwise defines models.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

try:
    from gridtrust.contracts.evidence import (  # type: ignore
        Observation,
        RawRef,
        Source,
        SourceAdapter,
    )
except ImportError:
    ClaimType = Literal["exists", "absent", "position", "attribute", "connectivity"]
    ObservationStatus = Literal["active", "accepted", "refuted"]

    class Source(BaseModel):
        id: str
        kind: str
        label: str
        synthetic: bool = True
        prior: float
        alpha: float
        beta: float
        half_life_days: int
        position_sigma_m: float

    class RawRef(BaseModel):
        uri: str
        page: int = 1
        snippet: str
        photo: str | None = None

    class Observation(BaseModel):
        id: str
        source_id: str
        lineage_id: str | None = None
        observed_at: str
        ingested_at: str | None = None
        target_asset_id: str | None = None
        geom: dict[str, Any] | None = None
        claim: ClaimType
        value: dict[str, Any] = Field(default_factory=dict)
        extractor_confidence: float = 1.0
        position_sigma_m: float | None = None
        status: ObservationStatus = "active"
        raw_ref: RawRef

    class SourceAdapter(Protocol):
        source: Source

        def read(self, bronze_path: str) -> Iterable[Observation]: ...
