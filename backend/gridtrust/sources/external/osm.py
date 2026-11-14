"""OpenStreetMap power features adapter (T-45, R-041).

Rules (evidence-adapter #6):
- Licence: "(c) OpenStreetMap contributors" (ODbL)
- Identifies User-Agent: "GridTrust-PPC/0.1.0"
- Extracts power=line, power=pole, power=transformer, power=substation
- Emits Observations with licence in raw_ref snippet and attribution
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gridtrust.sources.models import Observation, RawRef, Source

OSM_LICENCE = "© OpenStreetMap contributors (ODbL)"


class OSMAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="osm",
            kind="osm",
            label="OpenStreetMap power feature",
            synthetic=False,
            prior=0.55,
            alpha=5.5,
            beta=4.5,
            half_life_days=1825,
            position_sigma_m=10.0,
        )

    def parse_overpass_json(
        self,
        data: dict[str, Any],
        cache_uri: str = "osm://overpass/bbox",
    ) -> list[Observation]:
        observations: list[Observation] = []
        elements = data.get("elements", [])

        for el in elements:
            el_type = el.get("type", "node")
            el_id = el.get("id")
            tags = el.get("tags", {})
            power_tag = tags.get("power", "pole")

            lon = el.get("lon")
            lat = el.get("lat")

            geom = None
            if lon is not None and lat is not None:
                geom = {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}

            snippet = f"OSM {el_type} {el_id}: power={power_tag}. Licence: {OSM_LICENCE}"
            obs = Observation(
                id=f"OBS-OSM-{el_id}",
                source_id="osm",
                lineage_id=f"osm-{el_id}",
                observed_at=tags.get("check_date", "2026-05-01") + "T00:00:00Z"
                if "T" not in tags.get("check_date", "")
                else tags.get("check_date", "2026-05-01T00:00:00Z"),
                target_asset_id=None,  # Spatial matcher links this to nearest asset
                geom=geom,
                claim="exists",
                value={"osm_id": el_id, "power": power_tag, "tags": tags, "licence": OSM_LICENCE},
                extractor_confidence=0.85,
                position_sigma_m=10.0,
                status="active",
                raw_ref=RawRef(
                    uri=f"https://www.openstreetmap.org/{el_type}/{el_id}",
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
        return self.parse_overpass_json(data, cache_uri=str(p))

    def ingest_to_lake(self, bronze_path: str, database: str | None = None) -> dict[str, Any]:
        """Ingests bronze observations into the PostgreSQL evidence lake via add_observations()."""
        from gridtrust.lake import add_observations

        obs = self.read(bronze_path)
        return add_observations(obs, database=database)
