"""Tests for legacy map maker and ground truth generator (T-72, R-p1-012)."""

import json
from pathlib import Path

from gridtrust.scenarios.legacy_maker import build_legacy_scenario


def test_build_legacy_scenario_from_fixtures(tmp_path):
    repo_root = Path(__file__).resolve().parents[3]
    observed_file = repo_root / "data" / "fixtures" / "real_demo" / "mapillary" / "features.geojson"
    assert observed_file.exists(), f"{observed_file} must exist"

    out_dir = tmp_path / "real_demo"
    res = build_legacy_scenario(observed_file, out_dir)

    assert res["n_legacy_assets"] > 10
    assert res["n_mutations"] == 11

    legacy_file = Path(res["legacy_file"])
    gt_file = Path(res["ground_truth_file"])
    attrib_file = Path(res["attribution_file"])

    assert legacy_file.exists()
    assert gt_file.exists()
    assert attrib_file.exists()

    # Verify GeoJSON valid
    legacy_data = json.loads(legacy_file.read_text(encoding="utf-8"))
    assert legacy_data["type"] == "FeatureCollection"
    assert len(legacy_data["features"]) == res["n_legacy_assets"]

    # Verify Ground Truth mutations
    gt_data = json.loads(gt_file.read_text(encoding="utf-8"))
    assert len(gt_data) == 11

    kinds = [m["expected_discrepancy_kind"] for m in gt_data]
    assert kinds.count("moved") == 3
    assert kinds.count("missing_in_gis") == 3
    assert kinds.count("ghost_in_gis") == 2
    assert kinds.count("attribute_mismatch") == 3


def test_committed_real_demo_legacy_fixtures():
    repo_root = Path(__file__).resolve().parents[3]
    legacy_file = repo_root / "data" / "fixtures" / "real_demo" / "legacy.geojson"
    gt_file = repo_root / "data" / "fixtures" / "real_demo" / "ground_truth.json"
    attrib_file = repo_root / "data" / "fixtures" / "real_demo" / "ATTRIBUTION.md"

    assert legacy_file.exists()
    assert gt_file.exists()
    assert attrib_file.exists()

    gt_data = json.loads(gt_file.read_text(encoding="utf-8"))
    assert len(gt_data) == 11
