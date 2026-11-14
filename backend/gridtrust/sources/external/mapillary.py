"""Mapillary utility-pole point detections adapter (T-45, R-041).

Rules (evidence-adapter #6):
- Licence: "(c) Mapillary (CC-BY-SA, attribution required)"
- Parses point detections for utility poles and street lights
- Emits Observations with licence and photo linkback
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gridtrust.sources.models import Observation, RawRef, Source

MAPILLARY_LICENCE = "© Mapillary (CC-BY-SA)"


class MapillaryAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="mapillary",
            kind="mapillary",
            label="Mapillary detection",
            synthetic=True,
            prior=0.60,
            alpha=6.0,
            beta=4.0,
            half_life_days=1095,
            position_sigma_m=8.0,
        )

    def parse_detections_geojson(
        self,
        fc: dict[str, Any],
        source_uri: str = "https://www.mapillary.com",
    ) -> list[Observation]:
        observations: list[Observation] = []
        features = fc.get("features", [])

        for feat in features:
            props = feat.get("properties", {})
            geom = feat.get("geometry")
            det_id = props.get("id") or props.get("image_id", "det")
            value_tag = props.get("value", "object--support--utility-pole")
            first_seen = props.get("first_seen_at", "2026-06-15T12:00:00Z")

            snippet = f"Mapillary detection {det_id}: {value_tag}. Licence: {MAPILLARY_LICENCE}"
            obs = Observation(
                id=f"OBS-MAP-{det_id}",
                source_id="mapillary",
                lineage_id=str(det_id),
                observed_at=first_seen,
                target_asset_id=None,  # Spatial matcher links to nearest pole
                geom=geom,
                claim="exists",
                value={
                    "detection_id": det_id,
                    "object_type": value_tag,
                    "confidence": props.get("score", 0.88),
                    "licence": MAPILLARY_LICENCE,
                },
                extractor_confidence=props.get("score", 0.88),
                position_sigma_m=8.0,
                status="active",
                raw_ref=RawRef(
                    uri=f"https://www.mapillary.com/app/?focus=map&pKey={det_id}",
                    page=1,
                    snippet=snippet,
                ),
            )
            observations.append(obs)

        return observations

    def read(self, bronze_path: str) -> Iterable[Observation]:
        p = Path(bronze_path)
        if not p.exists():
            return []
        data = json.loads(p.read_text(encoding="utf-8"))
        return self.parse_detections_geojson(data, source_uri=str(p))

    def ingest_to_lake(self, bronze_path: str, database: str | None = None) -> dict[str, Any]:
        """Ingests bronze observations into the PostgreSQL evidence lake via add_observations()."""
        from gridtrust.lake import add_observations

        obs = self.read(bronze_path)
        return add_observations(obs, database=database)
