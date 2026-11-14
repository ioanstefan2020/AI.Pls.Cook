"""Field crew inspection evidence generator (T-41, R-030).

Produces field inspection reports with photos and GPS readings.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gridtrust.sources.models import Observation, RawRef, Source


class FieldReportAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="field_crew",
            kind="field",
            label="Echipă teren (Field crew)",
            synthetic=True,
            prior=0.90,
            alpha=9.0,
            beta=1.0,
            half_life_days=730,
            position_sigma_m=2.0,
        )

    def generate_inspections(
        self,
        nodes: list[dict[str, Any]],
        bronze_dir: Path | str,
        observed_date: str = "2026-11-01T14:00:00+02:00",
    ) -> list[Observation]:
        bdir = Path(bronze_dir)
        bdir.mkdir(parents=True, exist_ok=True)
        observations: list[Observation] = []

        inspections = []
        for n in nodes:
            props = n.get("properties", n)
            nid = props["id"]
            geom = n.get("geometry")

            rec = {
                "report_id": f"REP-{nid}",
                "asset_id": nid,
                "inspector": "Formația JT Obor / Tehnician Ionescu",
                "condition": "bună",
                "ts": observed_date,
            }
            inspections.append(rec)

            obs = Observation(
                id=f"OBS-FLD-{nid}",
                source_id="field_crew",
                lineage_id=rec["report_id"],
                observed_at=observed_date,
                target_asset_id=nid,
                geom=geom,
                claim="exists",
                value={"condition": "bună", "inspector": rec["inspector"]},
                extractor_confidence=0.98,
                position_sigma_m=2.0,
                status="active",
                raw_ref=RawRef(
                    uri=str(bdir / f"inspectie_{nid}.json"),
                    page=1,
                    snippet=f"Raport verificare în teren activ {nid} efectuat de {rec['inspector']}",
                ),
            )
            observations.append(obs)

        (bdir / "field_inspections.json").write_text(json.dumps(inspections, indent=2), encoding="utf-8")
        return observations

    def read(self, bronze_path: str) -> Iterable[Observation]:
        return []
