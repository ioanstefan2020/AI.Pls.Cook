"""R-030 Evidence generators for work orders, ATR/PIF, smart meters, field reports, and citizen reports."""

from pathlib import Path

from gridtrust.sources.generators.atr_pif import ATRAdapter, PIFAdapter
from gridtrust.sources.generators.citizen_reports import CitizenReportAdapter
from gridtrust.sources.generators.field_reports import FieldReportAdapter
from gridtrust.sources.generators.pipeline import run_evidence_pipeline
from gridtrust.sources.generators.smart_meters import SmartMeterAdapter
from gridtrust.sources.generators.work_orders import WorkOrderAdapter
from gridtrust.sources.models import Observation

REPO = Path(__file__).resolve().parents[3]
FIXTURE_DIR = REPO / "data" / "fixtures" / "mini"


def test_r030_work_orders_generator(tmp_path):
    adapter = WorkOrderAdapter()
    assert adapter.source.id == "work_order"
    assert adapter.source.synthetic is True

    mutations = [
        {
            "kind": "move",
            "asset_id": "E-0451",
            "after": {
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[26.1021, 44.4305], [26.1030, 44.4311]],
                },
                "offset_m": 14.2,
            },
        }
    ]

    bronze_dir = tmp_path / "bronze" / "work_order"
    obs_list = adapter.generate_from_truth(mutations, bronze_dir)

    assert len(obs_list) == 1
    obs = obs_list[0]
    assert isinstance(obs, Observation)
    assert obs.source_id == "work_order"
    assert obs.target_asset_id == "E-0451"
    assert obs.position_sigma_m == 3.0  # per D-38 for surveyed route
    assert "cablu LES mutat" in obs.raw_ref.snippet
    assert Path(obs.raw_ref.uri).exists()


def test_r030_atr_pif_generator(tmp_path):
    atr_adapter = ATRAdapter()
    pif_adapter = PIFAdapter()

    assert atr_adapter.source.prior == 0.65
    assert pif_adapter.source.prior == 0.85
    assert atr_adapter.source.synthetic is True

    bronze_dir = tmp_path / "bronze" / "projects"
    obs_atr = atr_adapter.generate_for_project(
        project_id="PRJ-1044",
        client_code="C-000123",
        target_asset_id="N-CD-0031",
        bronze_dir=bronze_dir,
        prosumer_kw=5.0,
    )

    obs_pif = pif_adapter.generate_for_project(
        project_id="PRJ-1044",
        client_code="C-000123",
        target_asset_id="N-CD-0031",
        bronze_dir=bronze_dir,
        prosumer_kw=5.0,
    )

    assert isinstance(obs_atr, Observation)
    assert isinstance(obs_pif, Observation)

    # Must share lineage_id = project_id
    assert obs_atr.lineage_id == "PRJ-1044"
    assert obs_pif.lineage_id == "PRJ-1044"
    assert obs_atr.raw_ref.snippet != ""
    assert obs_pif.raw_ref.snippet != ""


def test_r030_smart_meters_generator(tmp_path):
    meter_adapter = SmartMeterAdapter()
    assert meter_adapter.source.synthetic is True
    clients = [
        {"code": "C-001", "pod": "POD-001", "node_id": "N-SP-1", "type": "consumer"},
        {"code": "C-002", "pod": "POD-002", "node_id": "N-SP-2", "type": "prosumer", "pv_kw": 6.0},
    ]

    bronze_dir = tmp_path / "bronze" / "meters"
    obs_list = meter_adapter.generate_for_clients(clients, bronze_dir)

    assert len(obs_list) == 2
    prosumer_obs = next(o for o in obs_list if o.target_asset_id == "N-SP-2")
    assert prosumer_obs.value["reverse_flow"] is True
    assert (bronze_dir / "ami_readings.json").exists()


def test_r030_field_reports_and_citizen_reports(tmp_path):
    fld_adapter = FieldReportAdapter()
    cit_adapter = CitizenReportAdapter()
    assert fld_adapter.source.synthetic is True
    assert cit_adapter.source.synthetic is True

    nodes = [{"id": "N-P-1", "properties": {"id": "N-P-1"}}]
    fld_obs = fld_adapter.generate_inspections(nodes, tmp_path / "field")
    cit_obs = cit_adapter.generate_reports(nodes, tmp_path / "citizen")

    assert len(fld_obs) == 1
    assert len(cit_obs) == 1
    assert fld_obs[0].source_id == "field_crew"
    assert cit_obs[0].source_id == "citizen"


def test_r030_full_evidence_pipeline(tmp_path):
    ground_truth = [
        {
            "kind": "move",
            "asset_id": "E-0451",
            "after": {
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[26.1021, 44.4305], [26.1030, 44.4311]],
                },
                "offset_m": 14.2,
            },
        }
    ]

    obs_all = run_evidence_pipeline(
        truth_network_dir=FIXTURE_DIR,
        ground_truth=ground_truth,
        bronze_root_dir=tmp_path / "bronze",
        seed=42,
    )

    assert len(obs_all) > 50  # broad coverage across zones
    source_ids = {o.source_id for o in obs_all}
    assert {"work_order", "atr", "pif", "smart_meter", "field_crew", "citizen"}.issubset(source_ids)
