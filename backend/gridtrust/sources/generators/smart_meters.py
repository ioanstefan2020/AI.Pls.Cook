"""Smart meter evidence generator and SourceAdapter (T-41, R-030).

Produces smart meter observation records (consumption, reverse flow for prosumers, active power).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from gridtrust.sources.models import Observation, RawRef, load_sources


class SmartMeterAdapter:
    def __init__(self) -> None:
        self.source = load_sources()["smart_meter"]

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

            val = {
                "parent": node_id,
                "reverse_flow": has_reverse_flow,
                "type": c_type,
                "meter_id": reading["meter_id"],
                "pod": pod,
                "attribute": "reverse_flow" if has_reverse_flow else "connectivity",
                "value": has_reverse_flow if has_reverse_flow else node_id,
            }
            obs = Observation(
                id=f"OBS-MTR-{code}",
                source_id="smart_meter",
                lineage_id=pod,
                observed_at=observed_date,
                target_asset_id=node_id,
                claim="connectivity" if not has_reverse_flow else "attribute",
                value=val,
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
            mid = r["meter_id"]
            obs_id = f"OBS-{mid}" if mid.startswith("MTR-") else f"OBS-MTR-{mid}"
            res.append(
                Observation(
                    id=obs_id,
                    source_id="smart_meter",
                    lineage_id=r["pod"],
                    observed_at=r["ts"],
                    target_asset_id=r.get("code") or r.get("node_id"),
                    claim="connectivity",
                    value={"parent": r.get("node_id"), **r},
                    extractor_confidence=1.0,
                    raw_ref=RawRef(
                        uri=str(p),
                        page=1,
                        snippet=f"Contor {r['meter_id']} POD {r['pod']}",
                    ),
                )
            )
        return res
