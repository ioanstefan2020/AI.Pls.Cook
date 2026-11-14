"""Smart meter evidence generator and SourceAdapter (T-41, R-030).

Produces smart meter observation records (consumption, reverse flow for prosumers, active power).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gridtrust.sources.models import Observation, RawRef, Source


class SmartMeterAdapter:
    def __init__(self) -> None:
        self.source = Source(
            id="smart_meter",
            kind="meter",
            label="Smart meters (AMI)",
            synthetic=True,
            prior=0.80,
            alpha=8.0,
            beta=2.0,
            half_life_days=90,
            position_sigma_m=1.0,
        )

    def generate_for_clients(
        self,
        clients: list[dict[str, Any]],
        bronze_dir: Path | str,
        observed_date: str = "2026-11-14T00:00:00+02:00",
    ) -> list[Observation]:
        bdir = Path(bronze_dir)
        bdir.mkdir(parents=True, exist_ok=True)
        observations: list[Observation] = []

        meter_records: list[dict[str, Any]] = []

        for c in clients:
            props = c.get("properties", c)
            code = props["code"]
            pod = props.get("pod", f"POD-{code}")
            node_id = props.get("node_id")
            c_type = props.get("type", "consumer")
            pv_kw = props.get("pv_kw")

            has_reverse_flow = c_type == "prosumer" and (pv_kw or 0) > 0
            reading = {
                "meter_id": f"MTR-{code}",
                "pod": pod,
                "node_id": node_id,
                "active_import_kwh": 342.5,
                "active_export_kwh": 185.0 if has_reverse_flow else 0.0,
                "has_reverse_flow": has_reverse_flow,
                "ts": observed_date,
            }
            meter_records.append(reading)

            obs = Observation(
                id=f"OBS-MTR-{code}",
                source_id="smart_meter",
                lineage_id=pod,
                observed_at=observed_date,
                target_asset_id=node_id,
                claim="connectivity" if not has_reverse_flow else "attribute",
                value={
                    "type": c_type,
                    "reverse_flow": has_reverse_flow,
                    "meter_id": reading["meter_id"],
                },
                extractor_confidence=1.0,
                status="active",
                raw_ref=RawRef(
                    uri=str(bdir / "ami_readings.json"),
                    page=1,
                    snippet=f"Contor inteligent {reading['meter_id']} asociat POD {pod} la nodul {node_id}",
                ),
            )
            observations.append(obs)

        # Write bronze AMI json
        (bdir / "ami_readings.json").write_text(json.dumps(meter_records, indent=2), encoding="utf-8")
        return observations

    def read(self, bronze_path: str) -> Iterable[Observation]:
        p = Path(bronze_path)
        if not p.exists():
            return []
        data = json.loads(p.read_text(encoding="utf-8"))
        res = []
        for r in data:
            res.append(
                Observation(
                    id=f"OBS-MTR-{r['meter_id']}",
                    source_id="smart_meter",
                    lineage_id=r["pod"],
                    observed_at=r["ts"],
                    target_asset_id=r["node_id"],
                    claim="connectivity",
                    value=r,
                    extractor_confidence=1.0,
                    raw_ref=RawRef(
                        uri=str(p),
                        page=1,
                        snippet=f"Contor {r['meter_id']} POD {r['pod']}",
                    ),
                )
            )
        return res
