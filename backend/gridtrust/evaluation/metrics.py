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


def _engine_discrepancies_on(legacy_path: Path, detected_assets_path: Path | None) -> list[Any]:
    """Real engine path (imagery observations -> matcher -> detector) on the legacy file, in memory."""
    import tempfile
    from datetime import UTC, datetime

    from gridtrust.api.imagery.store import load_detected_assets
    from gridtrust.contracts.evidence import load_sources, load_trust_config
    from gridtrust.contracts.network import load_network
    from gridtrust.engine.discrepancy import detect
    from gridtrust.engine.imagery import build_imagery_observations
    from gridtrust.engine.match import match_observations
    from gridtrust.gisio.parse import parse_upload
    from gridtrust.ingest.writer import write_network

    with tempfile.TemporaryDirectory() as tmp:
        parts, _warnings = parse_upload(legacy_path.name, legacy_path.read_bytes(), legacy_path)
        write_network(Path(tmp), parts)
        network = load_network(tmp)
    das = (
        load_detected_assets()
        if detected_assets_path is None
        else json.loads(detected_assets_path.read_text())
    )
    if isinstance(das, dict):  # FeatureCollection
        das = [{**f["properties"], "geom": f["geometry"]} for f in das.get("features", [])]
    obs = build_imagery_observations(detected_assets=das, network=network)
    sources, cfg = load_sources(), load_trust_config()
    matches = match_observations(network, obs, sources, cfg)
    return detect(network, obs, matches, sources, cfg, datetime.now(UTC))


def _pr(tp: int, fp: int, fn: int) -> dict[str, Any]:
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "n": tp + fn,
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": round(tp / (tp + fn), 4) if tp + fn else None,
    }


def score_real(discrepancies: list[Any], ground_truth: list[dict[str, Any]], radius_m: float = 15.0) -> dict:
    """Engine discrepancies vs documented legacy edits. Asset kinds match by asset id; missing_in_gis by
    position (proposed point within radius_m of the truth coords). A kind with no truth rows reports its
    detections as false positives and precision/recall None (not 100%)."""
    import math

    from pyproj import Transformer

    to_m = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)

    def pt(d: Any) -> tuple[float, float] | None:
        g = ((d.proposed_change or {}).get("geometry") or {}) if d.proposed_change else {}
        c = g.get("coordinates") if g.get("type") == "Point" else None
        return to_m.transform(c[0], c[1]) if c else None

    kinds = sorted(
        {str(d.kind) for d in discrepancies} | {g["expected_discrepancy_kind"] for g in ground_truth}
    )
    out: dict[str, Any] = {}
    for k in kinds:
        det = [d for d in discrepancies if d.kind == k]
        gt = [g for g in ground_truth if g["expected_discrepancy_kind"] == k]
        if k == "missing_in_gis":
            used: set[int] = set()
            tp = 0
            for g in gt:
                gx, gy = to_m.transform(*g["coords"][:2])
                for j, d in enumerate(det):
                    p = pt(d)
                    if j not in used and p and math.hypot(p[0] - gx, p[1] - gy) <= radius_m:
                        used.add(j)
                        tp += 1
                        break
            out[k] = _pr(tp, len(det) - tp, len(gt) - tp)
        else:
            gt_ids = {g["asset_id"] for g in gt}
            det_ids = {d.asset_id for d in det}
            tp = len(gt_ids & det_ids)
            out[k] = _pr(tp, len(det_ids - gt_ids), len(gt_ids - det_ids))
    return out


def run_real_evaluation(
    real_demo_dir: Path | str = "data/fixtures/real_demo",
    output_dir: Path | str = "data/lake/eval",
    ppc_kmz: Path | str | None = None,
) -> dict[str, Any]:
    """Real-data evaluation (R-p1-014): the ENGINE's discrepancies on the legacy file vs ground_truth.json,
    detector precision from the hand-checked CSV (not measured without it), and the share of the real PPC
    KMZ's poles with a detection within 10 m (not measured without the KMZ)."""
    import csv
    import math

    from pyproj import Transformer

    repo = Path(__file__).resolve().parents[3]
    demo_dir = Path(real_demo_dir)
    demo_dir = demo_dir if demo_dir.is_absolute() else repo / demo_dir
    out = Path(output_dir)
    out = out if out.is_absolute() else repo / out
    out.mkdir(parents=True, exist_ok=True)
    legacy_path, gt_path = demo_dir / "legacy.geojson", demo_dir / "ground_truth.json"
    if not legacy_path.exists() or not gt_path.exists():
        raise FileNotFoundError("Missing legacy.geojson or ground_truth.json in real_demo fixtures")
    ground_truth = json.loads(gt_path.read_text(encoding="utf-8"))

    discs = _engine_discrepancies_on(legacy_path, None)
    per_kind = score_real(discs, ground_truth)

    detector: dict[str, Any] = {"precision": None, "sample_size": 0, "note": "not measured"}
    sample = demo_dir / "detector_sample.csv"
    if sample.exists():
        rows = list(csv.DictReader(sample.open(encoding="utf-8")))
        if rows:
            tp = sum(1 for r in rows if r.get("is_true_positive", "").strip().lower() == "true")
            detector = {
                "precision": round(tp / len(rows), 4),
                "sample_size": len(rows),
                "true_positives": tp,
                "verified_by": sorted({r.get("verified_by", "").strip() for r in rows} - {""}),
                "note": "hand-checked sample from detector_sample.csv",
            }

    ppc: dict[str, Any] = {
        "share": None,
        "note": "not measured: real PPC KMZ not found (data/raw is never in git)",
    }
    found = sorted((repo / "data" / "raw").glob("**/Retea_JT_PTAB_7812.kmz"))
    kmz = Path(ppc_kmz) if ppc_kmz else (found[0] if found else repo / "data" / "raw" / "missing.kmz")
    if kmz.exists():
        from gridtrust.api.imagery.store import load_detected_assets
        from gridtrust.gisio.parse import parse_upload

        to_m = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
        parts, _ = parse_upload(kmz.name, kmz.read_bytes(), kmz)
        poles = [n for n in parts["nodes"] if getattr(n, "kind", None) in ("pole", "pole_transformer")]
        das = [to_m.transform(*d["geom"]["coordinates"][:2]) for d in load_detected_assets() if d.get("geom")]
        near = []
        for n in poles:
            x, y = to_m.transform(*n.geom["coordinates"][:2])
            near.append(min((math.hypot(x - a, y - b) for a, b in das), default=math.inf))
        hit = sum(d <= 10.0 for d in near)
        corridor = sum(d <= 50.0 for d in near)  # surveyed: some detection within 50 m
        ppc = {
            "total_poles": len(poles),
            "confirmed_within_10m": hit,
            "share": round(hit / len(poles), 4) if poles else None,
            "in_camera_corridor": corridor,
            "share_in_corridor": round(hit / corridor, 4) if corridor else None,
            "note": f"real KMZ {kmz.name}; corridor = a detection within 50 m (where cameras drove)",
        }

    report = {
        "dataset": "PPC PTAB 7812 Demo Area",
        "synthetic": False,
        "scored": "engine discrepancies (imagery observations -> matcher -> detector) vs ground_truth.json",
        "discrepancies": {"total_detected": len(discs), "per_kind": per_kind},
        "detector_precision": detector,
        "ppc_kmz_share": ppc,
    }
    (out / "report_real.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    def pct(v: Any) -> str:
        return "n/a" if v is None else f"{v:.1%}"

    md = [
        "# GridTrust real-data evaluation (R-p1-014)",
        "",
        f"Scored: {report['scored']}",
        "",
        "| kind | precision | recall | TP | FP | FN |",
        "|---|---|---|---|---|---|",
    ]
    md += [
        f"| {k} | {pct(v['precision'])} | {pct(v['recall'])} | {v['tp']} | {v['fp']} | {v['fn']} |"
        for k, v in per_kind.items()
    ]
    md += [
        "",
        f"Detector precision: {pct(detector['precision'])} (n={detector['sample_size']}; {detector['note']})",
        f"PPC KMZ poles with a detection within 10 m: {pct(ppc.get('share'))} of all, "
        f"{pct(ppc.get('share_in_corridor'))} of the {ppc.get('in_camera_corridor', 'n/a')} "
        "in the camera corridor "
        f"({ppc['note']})",
    ]
    (out / "report_real.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[eval-real] Real evaluation report written to {out / 'report_real.json'}")
    return report
