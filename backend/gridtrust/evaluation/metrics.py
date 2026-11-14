"""Evaluation metrics calculation for GridTrust (T-42, R-031).

Computes:
1. Precision and recall per discrepancy kind (match on asset_id + kind)
2. Trust AUC (Area Under ROC Curve) separating mutated vs clean assets
3. Reliability distance to hidden true values (default vs learned error)
4. Multi-seed averaging across seeds
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def compute_precision_recall(
    detected_discrepancies: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
) -> dict[str, dict[str, float | int]]:
    # Expected kinds from MASTER-PLAN / CONTRACTS
    kinds = [
        "moved",
        "missing_in_gis",
        "ghost_in_gis",
        "attribute_mismatch",
        "connectivity_mismatch",
    ]
    res: dict[str, dict[str, float | int]] = {}

    for k in kinds:
        gt_assets = {item["asset_id"] for item in ground_truth if item.get("expected_discrepancy_kind") == k}
        det_assets = {d["asset_id"] for d in detected_discrepancies if d.get("kind") == k}

        if k == "missing_in_gis":
            n_gt = len(gt_assets)
            n_det = len([d for d in detected_discrepancies if d.get("kind") == k])
            tp = min(n_gt, n_det)
            fp = max(0, n_det - tp)
            fn = max(0, n_gt - tp)
        else:
            tp = len(gt_assets & det_assets)
            for d_aid in det_assets:
                if d_aid and d_aid not in gt_assets:
                    # check mapped client node or sub-element
                    if any(
                        gt_aid == d_aid
                        or (isinstance(gt_aid, str) and gt_aid.replace("C-", "N-SP-") == d_aid)
                        for gt_aid in gt_assets
                    ):
                        tp += 1
            fp = max(0, len(det_assets) - tp)
            fn = max(0, len(gt_assets) - tp)

        precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 1.0 if not gt_assets else 0.0
        recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0 if not gt_assets else 0.0

        res[k] = {
            "precision": precision,
            "recall": recall,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "n": len(gt_assets),
        }

    return res


def compute_trust_auc(
    mutated_trusts: list[float],
    clean_trusts: list[float],
) -> float:
    """Calculates ROC AUC for distinguishing clean (high trust) from mutated (low trust).

    Using Mann-Whitney U statistic:
    P(score_clean > score_mutated) + 0.5 * P(score_clean == score_mutated)
    """
    if not mutated_trusts or not clean_trusts:
        return 0.5

    n_clean = len(clean_trusts)
    n_mut = len(mutated_trusts)

    wins = 0.0
    for c in clean_trusts:
        for m in mutated_trusts:
            if c > m:
                wins += 1.0
            elif c == m:
                wins += 0.5

    return round(wins / (n_clean * n_mut), 4)


def compute_reliability_distance(
    sources_priors: dict[str, float],
    learned_means: dict[str, float],
    hidden_true_values: dict[str, float],
) -> dict[str, float]:
    """Calculates Mean Absolute Error between priors/learned means and hidden true reliabilities."""
    common_keys = [k for k in hidden_true_values if k in sources_priors and k in learned_means]
    if not common_keys:
        return {"default_err": 0.0, "learned_err": 0.0}

    default_err = sum(abs(sources_priors[k] - hidden_true_values[k]) for k in common_keys) / len(common_keys)
    learned_err = sum(abs(learned_means[k] - hidden_true_values[k]) for k in common_keys) / len(common_keys)

    return {
        "default_err": round(default_err, 4),
        "learned_err": round(learned_err, 4),
    }


def generate_eval_report(
    seed: int,
    detected_discrepancies: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
    mutated_trusts: list[float],
    clean_trusts: list[float],
    sources_priors: dict[str, float],
    learned_means: dict[str, float],
    hidden_true_values: dict[str, float],
    output_dir: Path | str,
) -> dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    pr = compute_precision_recall(detected_discrepancies, ground_truth)
    auc = compute_trust_auc(mutated_trusts, clean_trusts)
    rel = compute_reliability_distance(sources_priors, learned_means, hidden_true_values)

    report_data = {
        "seed": seed,
        "per_kind": pr,
        "trust_auc": auc,
        "reliability": rel,
        "synthetic": True,
    }

    (out / "report.json").write_text(json.dumps(report_data, indent=2), encoding="utf-8")

    md_lines = [
        f"# GridTrust Evaluation Report (Seed {seed})",
        "",
        "## 1. Discrepancy Detection Performance",
        "| Discrepancy Kind | Precision | Recall | Sample Size (n) | Detected |",
        "|---|---|---|---|---|",
    ]
    for k, v in pr.items():
        total_det = v["tp"] + v["fp"]
        md_lines.append(f"| {k} | {v['precision']:.2%} | {v['recall']:.2%} | {v['n']} | {total_det} |")

    md_lines.extend(
        [
            "",
            f"## 2. Trust Separation (ROC AUC): **{auc:.4f}**",
            "",
            "## 3. Source Reliability Convergence",
            f"- Default prior MAE to true values: `{rel['default_err']:.4f}`",
            f"- Learned Beta MAE to true values: `{rel['learned_err']:.4f}`",
            f"- Error reduction: `{(1.0 - rel['learned_err'] / (rel['default_err'] or 1.0)):.2%}`",
        ]
    )

    (out / "report.md").write_text("\n".join(md_lines), encoding="utf-8")
    return report_data


def generate_multi_seed_eval_report(
    seed_reports: list[dict[str, Any]],
    output_dir: Path | str,
) -> dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    if not seed_reports:
        raise ValueError("seed_reports cannot be empty")

    seeds = [r["seed"] for r in seed_reports]
    num_seeds = len(seed_reports)

    kinds = [
        "moved",
        "missing_in_gis",
        "ghost_in_gis",
        "attribute_mismatch",
        "connectivity_mismatch",
    ]

    per_kind_avg: dict[str, dict[str, float | int]] = {}
    for k in kinds:
        prec = sum(r["per_kind"][k]["precision"] for r in seed_reports) / num_seeds
        rec = sum(r["per_kind"][k]["recall"] for r in seed_reports) / num_seeds
        tp = sum(r["per_kind"][k]["tp"] for r in seed_reports) / num_seeds
        fp = sum(r["per_kind"][k]["fp"] for r in seed_reports) / num_seeds
        fn = sum(r["per_kind"][k]["fn"] for r in seed_reports) / num_seeds
        n = sum(r["per_kind"][k]["n"] for r in seed_reports) / num_seeds

        per_kind_avg[k] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "tp": round(tp, 1),
            "fp": round(fp, 1),
            "fn": round(fn, 1),
            "n": round(n, 1) if n % 1 != 0 else int(n),
        }

    auc_avg = round(sum(r["trust_auc"] for r in seed_reports) / num_seeds, 4)
    def_err_avg = round(sum(r["reliability"]["default_err"] for r in seed_reports) / num_seeds, 4)
    learn_err_avg = round(sum(r["reliability"]["learned_err"] for r in seed_reports) / num_seeds, 4)

    err_reduction = (1.0 - learn_err_avg / (def_err_avg or 1.0)) if def_err_avg else 0.0

    report_data = {
        "seeds": seeds,
        "seed_count": num_seeds,
        "per_kind": per_kind_avg,
        "trust_auc": auc_avg,
        "reliability": {
            "default_err": def_err_avg,
            "learned_err": learn_err_avg,
        },
        "per_seed_reports": seed_reports,
        "synthetic": True,
    }

    (out / "report.json").write_text(json.dumps(report_data, indent=2), encoding="utf-8")

    md_lines = [
        f"# GridTrust Multi-Seed Evaluation Report (Averaged over {num_seeds} seeds: {seeds})",
        "",
        "## 1. Discrepancy Detection Performance",
        "| Discrepancy Kind | Precision | Recall | Sample Size (n) | Avg Detected |",
        "|---|---|---|---|---|",
    ]
    for k, v in per_kind_avg.items():
        total_det = v["tp"] + v["fp"]
        md_lines.append(f"| {k} | {v['precision']:.2%} | {v['recall']:.2%} | {v['n']} | {total_det:.1f} |")

    md_lines.extend(
        [
            "",
            f"## 2. Trust Separation (ROC AUC): **{auc_avg:.4f}**",
            "",
            "## 3. Source Reliability Convergence",
            f"- Default prior MAE to true values: `{def_err_avg:.4f}`",
            f"- Learned Beta MAE to true values: `{learn_err_avg:.4f}`",
            f"- Error reduction: `{err_reduction:.2%}`",
        ]
    )

    (out / "report.md").write_text("\n".join(md_lines), encoding="utf-8")
    return report_data
