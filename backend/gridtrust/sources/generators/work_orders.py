"""Work order evidence generator and SourceAdapter (T-41, R-030).

Produces realistic closed work orders (WFM) in Romanian text.
Sets Observation.position_sigma_m (2-5 m) on asset-linked work orders per TEAM-UPDATE (D-38).
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gridtrust.sources.models import Observation, RawRef, Source


class WorkOrderAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="work_order",
            kind="work_order",
            label="Closed work orders (WFM)",
            synthetic=True,
            prior=0.75,
            alpha=7.5,
            beta=2.5,
            half_life_days=730,
            position_sigma_m=30.0,
        )

    def generate_from_truth(
        self,
        ground_truth: list[dict[str, Any]],
        bronze_dir: Path | str,
        observed_date: str = "2026-10-25T10:00:00+03:00",
    ) -> list[Observation]:
        bdir = Path(bronze_dir)
        bdir.mkdir(parents=True, exist_ok=True)
        observations: list[Observation] = []

        obs_counter = 0
        for item in ground_truth:
            kind = item["kind"]
            asset_id = item["asset_id"]

            if kind == "move":
                obs_counter += 1
                wo_id = f"WO-{2290 + obs_counter}"
                doc_path = bdir / f"{wo_id}.txt"
                snippet = (
                    f"cablu LES mutat pe partea dreapta a sensului giratoriu, "
                    f"traseu modificat cu {item['after'].get('offset_m', 14.2)} m"
                )
                doc_content = (
                    f"SOCIETATEA DE DISTRIBUTIE ENERGIE ELECTRICA\n"
                    f"ORDIN DE LUCRU NR. {wo_id}\n"
                    f"Data finalizarii: 2026-10-25\n"
                    f"Zona: PT 1234 Str. Florilor\n"
                    f"Target Asset: {asset_id}\n"
                    f"Descriere: Lucrare de deviere cablu subteran 0.4kV.\n"
                    f"Constatare in teren: {snippet}.\n"
                )
                doc_path.write_text(doc_content, encoding="utf-8")

                obs = Observation(
                    id=f"OBS-WO-{obs_counter:03d}",
                    source_id="work_order",
                    lineage_id=wo_id,
                    observed_at=observed_date,
                    target_asset_id=asset_id,
                    geom=item["after"]["geometry"],
                    claim="position",
                    value={"route": "proposed", "offset_m": item["after"].get("offset_m", 14.2)},
                    extractor_confidence=0.92,
                    position_sigma_m=3.0,  # Asset-linked surveyed work order
                    status="active",
                    raw_ref=RawRef(
                        uri=str(doc_path),
                        page=1,
                        snippet=snippet,
                    ),
                )
                observations.append(obs)

            elif kind in ("lea_to_les", "attribute_change"):
                obs_counter += 1
                wo_id = f"WO-{2300 + obs_counter}"
                doc_path = bdir / f"{wo_id}.txt"
                c_type = item["after"]["attrs"].get("conductor_type", "NA2XBY")
                snippet = f"Inlocuire conductor pe tronsonul {asset_id}, montat cablu {c_type}"
                doc_content = (
                    f"SOCIETATEA DE DISTRIBUTIE ENERGIE ELECTRICA\n"
                    f"ORDIN DE LUCRU NR. {wo_id}\n"
                    f"Data finalizarii: 2026-09-18\n"
                    f"Target Asset: {asset_id}\n"
                    f"Constatare in teren: {snippet}.\n"
                )
                doc_path.write_text(doc_content, encoding="utf-8")

                obs = Observation(
                    id=f"OBS-WO-{obs_counter:03d}",
                    source_id="work_order",
                    lineage_id=wo_id,
                    observed_at=observed_date,
                    target_asset_id=asset_id,
                    claim="attribute",
                    value=item["after"]["attrs"],
                    extractor_confidence=0.95,
                    status="active",
                    raw_ref=RawRef(
                        uri=str(doc_path),
                        page=1,
                        snippet=snippet,
                    ),
                )
                observations.append(obs)

        return observations

    def read(self, bronze_path: str) -> Iterable[Observation]:
        # Reads bronze work order directory and parses observations
        bdir = Path(bronze_path)
        if not bdir.exists():
            return []
        obs_list: list[Observation] = []
        for f in sorted(bdir.glob("*.txt")):
            text = f.read_text(encoding="utf-8")
            lines = {
                line.split(":", 1)[0].strip(): line.split(":", 1)[1].strip()
                for line in text.splitlines()
                if ":" in line
            }
            target_asset = lines.get("Target Asset")
            if target_asset:
                snippet = lines.get("Constatare in teren", "Lucrare executata in teren")
                obs_list.append(
                    Observation(
                        id=f"OBS-WO-{f.stem}",
                        source_id="work_order",
                        lineage_id=f.stem,
                        observed_at=lines.get("Data finalizarii", "2026-10-25") + "T10:00:00+03:00",
                        target_asset_id=target_asset,
                        claim="position" if "mutat" in snippet else "attribute",
                        value={"snippet": snippet},
                        extractor_confidence=0.90,
                        position_sigma_m=3.0,
                        raw_ref=RawRef(uri=str(f), page=1, snippet=snippet),
                    )
                )
        return obs_list
