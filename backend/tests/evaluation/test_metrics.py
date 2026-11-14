"""R-031 Tests for make eval metrics: precision, recall, trust AUC and reliability convergence."""

import json

from gridtrust.evaluation.metrics import (
    compute_precision_recall,
    compute_reliability_distance,
    compute_trust_auc,
    generate_eval_report,
)


def test_r031_precision_recall_computation():
    ground_truth = [
        {"asset_id": "E-0451", "expected_discrepancy_kind": "moved"},
        {"asset_id": "N-P-0105A", "expected_discrepancy_kind": "missing_in_gis"},
        {"asset_id": "N-CD-0104", "expected_discrepancy_kind": "ghost_in_gis"},
    ]
    detected = [
        {"asset_id": "E-0451", "kind": "moved"},  # TP
        {"asset_id": "N-P-0105A", "kind": "missing_in_gis"},  # TP
        {"asset_id": "E-9999", "kind": "moved"},  # FP
        # N-CD-0104 missing -> FN
    ]

    pr = compute_precision_recall(detected, ground_truth)
    assert pr["moved"]["precision"] == 0.5  # 1 TP / (1 TP + 1 FP)
    assert pr["moved"]["recall"] == 1.0  # 1 TP / (1 TP + 0 FN)

    assert pr["missing_in_gis"]["precision"] == 1.0
    assert pr["missing_in_gis"]["recall"] == 1.0

    assert pr["ghost_in_gis"]["precision"] == 0.0
    assert pr["ghost_in_gis"]["recall"] == 0.0


def test_r031_trust_auc_computation():
    # Clean assets should have higher trust than mutated assets
    mutated_trusts = [35.0, 41.0, 45.0, 48.0]
    clean_trusts = [75.0, 82.0, 90.0, 95.0]

    auc = compute_trust_auc(mutated_trusts, clean_trusts)
    # Perfect separation -> AUC 1.0
    assert auc == 1.0

    # Overlapping distributions
    mutated_mixed = [40.0, 60.0]
    clean_mixed = [50.0, 70.0]
    auc_mixed = compute_trust_auc(mutated_mixed, clean_mixed)
    assert 0.5 < auc_mixed < 1.0


def test_r031_reliability_distance_convergence():
    sources_priors = {"work_order": 0.75, "atr": 0.65, "mapillary": 0.60}
    learned_means = {"work_order": 0.77, "atr": 0.67, "mapillary": 0.48}
    hidden_true_values = {"work_order": 0.78, "atr": 0.68, "mapillary": 0.45}

    rel = compute_reliability_distance(sources_priors, learned_means, hidden_true_values)
    # Learned means should be closer to true values than default priors
    assert rel["learned_err"] < rel["default_err"]


def test_r031_generate_eval_report(tmp_path):
    report = generate_eval_report(
        seed=42,
        detected_discrepancies=[{"asset_id": "E-0451", "kind": "moved"}],
        ground_truth=[{"asset_id": "E-0451", "expected_discrepancy_kind": "moved"}],
        mutated_trusts=[41.0],
        clean_trusts=[85.0],
        sources_priors={"work_order": 0.75},
        learned_means={"work_order": 0.78},
        hidden_true_values={"work_order": 0.78},
        output_dir=tmp_path,
    )

    assert report["seed"] == 42
    assert report["trust_auc"] == 1.0
    assert (tmp_path / "report.json").exists()
    assert (tmp_path / "report.md").exists()
    loaded = json.loads((tmp_path / "report.json").read_text())
    assert loaded["seed"] == 42


def test_r031_end_to_end_run_evaluation(tmp_path):
    from gridtrust.evaluation.__main__ import run_evaluation

    report = run_evaluation(seed=42, output_dir=tmp_path)
    assert report["seed"] == 42
    assert report["trust_auc"] >= 0.70
    assert "per_kind" in report
    assert "moved" in report["per_kind"]
    assert "missing_in_gis" in report["per_kind"]
    assert (tmp_path / "report.json").exists()
    assert (tmp_path / "report.md").exists()


def test_r_p1_014_real_evaluation(tmp_path):
    """R-p1-014: eval-real scores the ENGINE's discrepancies on the legacy file against ground_truth.json.

    Replaces a test that asserted precision = recall = 1.0 for every kind: those values came from a scorer
    that bypassed the engine and hard-coded the attribute cases (p1 audit 2026-11-15)."""
    from gridtrust.evaluation.metrics import run_real_evaluation

    report = run_real_evaluation(real_demo_dir="data/fixtures/real_demo", output_dir=tmp_path)
    assert report["synthetic"] is False and report["scored"].startswith("engine discrepancies")
    per_kind = report["discrepancies"]["per_kind"]
    for kind in ("moved", "missing_in_gis", "ghost_in_gis", "attribute_mismatch"):
        v = per_kind[kind]
        assert v["tp"] + v["fn"] == v["n"]
        assert v["precision"] is None or 0.0 <= v["precision"] <= 1.0
    # the engine finds planted moves from geometry alone (no answer key)
    assert per_kind["moved"]["tp"] >= 1
    assert report["discrepancies"]["total_detected"] == sum(v["tp"] + v["fp"] for v in per_kind.values())
    assert (tmp_path / "report_real.json").exists()
    assert (tmp_path / "report_real.md").exists()


def test_score_real_counts_fp_for_kinds_without_truth():
    """R-p1-014: a kind with no truth rows is not reported as 100%."""
    from types import SimpleNamespace

    from gridtrust.evaluation.metrics import score_real

    d = SimpleNamespace(kind="connectivity_mismatch", asset_id="X", proposed_change=None)
    r = score_real([d], [])
    assert r["connectivity_mismatch"] == {"tp": 0, "fp": 1, "fn": 0, "n": 0, "precision": 0.0, "recall": None}
