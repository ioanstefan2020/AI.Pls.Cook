"""Tests for ScenarioFactory 7 mutation kinds (T-40, R-029)."""

import json
from pathlib import Path

from gridtrust.contracts.network import load_network
from gridtrust.scenarios.mutations import ScenarioFactory

REPO = Path(__file__).resolve().parents[3]
FIXTURE_DIR = REPO / "data" / "fixtures" / "mini"


def test_r029_scenario_factory_mutations(tmp_path):
    sf = ScenarioFactory(seed=42)
    gt = sf.apply_mutations(FIXTURE_DIR, tmp_path)

    # All 7 kinds present
    assert len(gt) >= 7
    kinds = {m["kind"] for m in gt}
    assert kinds == {
        "move",
        "insert_pole",
        "new_prosumer_branch",
        "removed_asset",
        "client_moved_pt",
        "lea_to_les",
        "attribute_change",
    }

    # Verify expected discrepancies mapping
    discrepancy_map = {m["kind"]: m["expected_discrepancy_kind"] for m in gt}
    assert discrepancy_map["move"] == "moved"
    assert discrepancy_map["insert_pole"] == "missing_in_gis"
    assert discrepancy_map["new_prosumer_branch"] == "missing_in_gis"
    assert discrepancy_map["removed_asset"] == "ghost_in_gis"
    assert discrepancy_map["client_moved_pt"] == "connectivity_mismatch"
    assert discrepancy_map["lea_to_les"] == "attribute_mismatch"
    assert discrepancy_map["attribute_change"] == "attribute_mismatch"

    # Verify ground_truth.json file was written
    gt_file = tmp_path / "ground_truth.json"
    assert gt_file.exists()
    loaded_gt = json.loads(gt_file.read_text())
    assert len(loaded_gt) == len(gt)

    # Verify truth network loads via load_network
    truth_net = load_network(str(tmp_path / "truth_network"))
    assert truth_net.get("N-P-0105A") is not None  # inserted pole exists
    assert truth_net.get("N-CD-0104") is None  # removed asset gone from truth


def test_r029_scenario_factory_custom_counts(tmp_path):
    sf = ScenarioFactory(seed=42)
    single_counts = {
        "move": 1,
        "insert_pole": 1,
        "new_prosumer_branch": 1,
        "removed_asset": 1,
        "client_moved_pt": 1,
        "lea_to_les": 1,
        "attribute_change": 1,
    }
    gt = sf.apply_mutations(FIXTURE_DIR, tmp_path, counts=single_counts)
    assert len(gt) == 7
    gt_file = tmp_path / "ground_truth.json"
    assert gt_file.exists()
    assert len(json.loads(gt_file.read_text())) == 7
