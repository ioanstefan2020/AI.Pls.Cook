"""Evidence contracts and models (re-exported from contracts/evidence.py).

Source of truth: docs/CONTRACTS.md section 2 and docs/TEAM-UPDATE.md (D-38).
"""

from __future__ import annotations

from gridtrust.contracts.evidence import (
    Observation,
    RawRef,
    Source,
    SourceAdapter,
    load_sources,
)

__all__ = [
    "Observation",
    "RawRef",
    "Source",
    "SourceAdapter",
    "load_sources",
]
