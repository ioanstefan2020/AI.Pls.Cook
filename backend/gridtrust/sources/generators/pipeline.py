"""Unified evidence generation pipeline with per-source noise knobs (T-41, R-030).

Produces bronze documents + silver Observations from the truth network:
- Work orders (Romanian text, position_sigma_m=3.0)
- ATR & PIF (paired project lineage)
- Smart meter readings (reverse flow flags)
- Field crew reports (covering 3 zones)
- Citizen reports & Mapillary-like detections
All flagged synthetic=True.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from gridtrust.sources.generators.atr_pif import ATRAdapter, PIFAdapter
from gridtrust.sources.generators.citizen_reports import CitizenReportAdapter
from gridtrust.sources.generators.field_reports import FieldReportAdapter
from gridtrust.sources.generators.smart_meters import SmartMeterAdapter
from gridtrust.sources.generators.work_orders import WorkOrderAdapter
from gridtrust.sources.models import Observation


def run_evidence_pipeline(
    truth_network_dir: Path | str,
    ground_truth: list[dict[str, Any]],
    bronze_root_dir: Path | str,
    noise_knobs: dict[str, Any] | None = None,
    seed: int = 42,
) -> list[Observation]:
    rng = random.Random(seed)
    knobs = noise_knobs or {
        "p_detect": 0.85,
        "p_false_positive": 0.05,
        "position_sigma_m": 2.0,
    }

    t_dir = Path(truth_network_dir)
    b_root = Path(bronze_root_dir)
    b_root.mkdir(parents=True, exist_ok=True)

    nodes = json.loads((t_dir / "nodes.geojson").read_text(encoding="utf-8"))["features"]
    clients = json.loads((t_dir / "clients.geojson").read_text(encoding="utf-8"))["features"]

    all_observations: list[Observation] = []

    # 1. Work Orders (with p_detect filter from noise knobs)
    wo_adapter = WorkOrderAdapter()
    wo_mutations = [m for m in ground_truth if rng.random() < knobs.get("p_detect", 0.85)]
    wo_obs = wo_adapter.generate_from_truth(wo_mutations, b_root / "work_order")
    all_observations.extend(wo_obs)

    # 2. ATR & PIF for prosumers
    atr_adapter = ATRAdapter()
    pif_adapter = PIFAdapter()
    for c in clients:
        if c.get("properties", {}).get("type") == "prosumer":
            code = c["properties"]["code"]
            nid = c["properties"].get("node_id", "N-SP-0123")
            prj_id = f"PRJ-{code.split('-')[-1]}"
            obs_atr = atr_adapter.generate_for_project(
                project_id=prj_id,
                client_code=code,
                target_asset_id=nid,
                bronze_dir=b_root / "projects",
            )
            obs_pif = pif_adapter.generate_for_project(
                project_id=prj_id,
                client_code=code,
                target_asset_id=nid,
                bronze_dir=b_root / "projects",
            )
            all_observations.extend([obs_atr, obs_pif])

    # 3. Smart Meters for all clients
    meter_adapter = SmartMeterAdapter()
    meter_obs = meter_adapter.generate_for_clients(clients, b_root / "meters")
    all_observations.extend(meter_obs)

    # 4. Field Crew Inspections covering all 3 zones
    fld_adapter = FieldReportAdapter()
    # Sample 40% of nodes across all zones to keep coverage high (>3 zones)
    sampled_nodes = [n for n in nodes if rng.random() < 0.40]
    fld_obs = fld_adapter.generate_inspections(sampled_nodes, b_root / "field")
    all_observations.extend(fld_obs)

    # 5. Citizen Reports
    cit_adapter = CitizenReportAdapter()
    cit_obs = cit_adapter.generate_reports(nodes, b_root / "citizen")
    all_observations.extend(cit_obs)

    return all_observations
