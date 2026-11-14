"""Citizen reports evidence generator (T-41, R-030).

Produces citizen complaint reports (e.g. leaning poles, low clearance cables).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gridtrust.sources.models import Observation, RawRef, Source


class CitizenReportAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="citizen",
            kind="citizen",
            label="Sesizări clienți (Citizen reports)",
            synthetic=True,
            prior=0.40,
            alpha=4.0,
            beta=6.0,
            half_life_days=60,
            position_sigma_m=50.0,
        )

    def generate_reports(
        self,
        nodes: list[dict[str, Any]],
        bronze_dir: Path | str,
        observed_date: str = "2026-11-10T09:00:00+02:00",
    ) -> list[Observation]:
        bdir = Path(bronze_dir)
        bdir.mkdir(parents=True, exist_ok=True)
        observations: list[Observation] = []

        reports = []
        for n in nodes[:5]:
            props = n.get("properties", n)
            nid = props["id"]
            geom = n.get("geometry")

            rec = {
                "ticket_id": f"SES-{nid}",
                "asset_id": nid,
                "text": f"Sesizare cetățean: stâlp {nid} prezintă înclinație vizibilă",
                "ts": observed_date,
            }
            reports.append(rec)

            obs = Observation(
                id=f"OBS-CIT-{nid}",
                source_id="citizen",
                lineage_id=rec["ticket_id"],
                observed_at=observed_date,
                target_asset_id=nid,
                geom=geom,
                claim="attribute",
                value={"defect": "înclinat"},
                extractor_confidence=0.70,
                position_sigma_m=50.0,
                status="active",
                raw_ref=RawRef(
                    uri=str(bdir / "sesizari_cetateni.json"),
                    page=1,
                    snippet=rec["text"],
                ),
            )
            observations.append(obs)

        (bdir / "sesizari_cetateni.json").write_text(json.dumps(reports, indent=2), encoding="utf-8")
        return observations

    def read(self, bronze_path: str) -> Iterable[Observation]:
        return []
