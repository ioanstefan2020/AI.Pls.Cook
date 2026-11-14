"""GridTrust Evaluation Runner (make eval, T-42, R-031).

Runs:
1. Scenario factory: applies seeded mutations to network
2. Evidence generators: produces evidence with per-source noise
3. Discrepancy matching & trust evaluation
4. Computes precision/recall, trust separation (AUC), and reliability convergence
5. Writes data/lake/eval/report.json and report.md
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import yaml

from gridtrust.contracts.evidence import load_sources
from gridtrust.evaluation.metrics import (
    generate_eval_report,
    generate_multi_seed_eval_report,
    run_real_evaluation,
)
from gridtrust.scenarios.mutations import ScenarioFactory
from gridtrust.sources.generators.pipeline import run_evidence_pipeline


def run_single_evaluation(
    seed: int = 42,
    output_dir: Path | str | None = None,
) -> dict[str, Any]:
    repo_root = Path(__file__).resolve().parents[3]
    out_dir = Path(output_dir) if output_dir else repo_root / "data" / "lake" / "eval"
    out_dir.mkdir(parents=True, exist_ok=True)

    fixture_dir = repo_root / "data" / "fixtures" / "mini"
    scenario_cfg_path = repo_root / "config" / "scenarios.yaml"

    cfg = {}
    if scenario_cfg_path.exists():
        cfg = yaml.safe_load(scenario_cfg_path.read_text(encoding="utf-8")) or {}

    hidden_true_reliabilities = cfg.get(
        "hidden_true_reliabilities",
        {
            "work_order": 0.78,
            "atr": 0.68,
            "pif": 0.88,
            "smart_meter": 0.82,
            "field_crew": 0.92,
            "citizen": 0.35,
            "mapillary": 0.45,
            "osm": 0.40,
        },
    )

    reg_sources = load_sources()
    sources_priors = {k: s.prior for k, s in reg_sources.items()}

    # 1. Apply mutations
    sf = ScenarioFactory(seed=seed)
    scenario_dir = out_dir / f"scenario_{seed}"
    ground_truth = sf.apply_mutations(fixture_dir, scenario_dir)

    # 2. Generate evidence pipeline
    bronze_dir = out_dir / f"bronze_{seed}"
    observations = run_evidence_pipeline(
        truth_network_dir=scenario_dir / "truth_network",
        ground_truth=ground_truth,
        bronze_root_dir=bronze_dir,
        noise_knobs=cfg.get("noise_knobs"),
        seed=seed,
    )

    # 3. Discrepancy detection & Trust calculation via real engine
    detected_discrepancies: list[dict[str, Any]] = []
    mutated_trusts: list[float] = []
    clean_trusts: list[float] = []
    client_node_map: dict[str, str] = {}

    # Real TrustEngine evaluation
    from datetime import UTC, datetime

    from gridtrust.contracts.evidence import load_trust_config
    from gridtrust.contracts.network import load_network
    from gridtrust.engine.discrepancy import detect
    from gridtrust.engine.match import match_observations
    from gridtrust.engine.reliability import agreement_for, beta_update
    from gridtrust.engine.trust import TrustEngine

    gis_network = load_network(str(fixture_dir))
    trust_cfg = load_trust_config()
    now = datetime.now(UTC)

    matches = match_observations(gis_network, observations, reg_sources, trust_cfg)
    discrepancies = detect(gis_network, observations, matches, reg_sources, trust_cfg, now)

    client_node_map = {c.code: c.node_id for c in gis_network.clients()}

    for d in discrepancies:
        detected_discrepancies.append(
            {
                "id": d.id,
                "asset_id": d.asset_id,
                "kind": d.kind,
                "confidence": d.confidence,
            }
        )

    # TrustEngine AUC evaluation on mapped nodes and edges
    engine = TrustEngine(gis_network, observations, matches, reg_sources, trust_cfg, now)
    gis_asset_ids = {n.id for n in gis_network.nodes()} | {e.id for e in gis_network.edges()}
    mutated_asset_ids = {item["asset_id"] for item in ground_truth}
    mutated_mapped = {
        client_node_map.get(aid, aid)
        for aid in mutated_asset_ids
        if client_node_map.get(aid, aid) in gis_asset_ids
    }

    mut_dict = engine.trust_for(mutated_mapped)
    mutated_trusts = [v.score for v in mut_dict.values()]

    clean_assets = [
        n.id for n in gis_network.nodes() if n.id not in mutated_mapped and n.kind != "substation"
    ] + [e.id for e in gis_network.edges() if e.id not in mutated_mapped]
    clean_dict = engine.trust_for(clean_assets[:50])
    clean_trusts = [v.score for v in clean_dict.values()]

    if not detected_discrepancies:
        raise RuntimeError("Engine discrepancy detection produced 0 discrepancies for scenario")

    # Dynamic Beta reliability learning from simulated reviewer decisions
    obs_by_id = {o.id: o for o in observations if o.id}
    gt_keys = {
        (
            gt_item["expected_discrepancy_kind"],
            client_node_map.get(gt_item["asset_id"], gt_item["asset_id"]),
        )
        for gt_item in ground_truth
    }
    gt_aids = {item[1] for item in gt_keys}

    alpha_deltas: dict[str, float] = {k: 0.0 for k in reg_sources}
    beta_deltas: dict[str, float] = {k: 0.0 for k in reg_sources}

    for d in discrepancies:
        is_true = (d.kind, d.asset_id) in gt_keys or (d.asset_id and d.asset_id in gt_aids)
        outcome = "approve" if is_true else "reject"
        supp = [obs_by_id[oid].source_id for oid in d.supporting if oid in obs_by_id]
        contra = [obs_by_id[oid].source_id for oid in d.contradicting if oid in obs_by_id]
        agreeing, disagreeing = agreement_for(outcome, supp, contra)
        deltas = beta_update(reg_sources, agreeing, disagreeing, "desk", trust_cfg)
        for sid, (da, db_) in deltas.items():
            alpha_deltas[sid] = alpha_deltas.get(sid, 0.0) + da
            beta_deltas[sid] = beta_deltas.get(sid, 0.0) + db_

    learned_means = {}
    for sid, s in reg_sources.items():
        total_a = s.alpha + alpha_deltas.get(sid, 0.0)
        total_b = s.beta + beta_deltas.get(sid, 0.0)
        learned_means[sid] = round(total_a / (total_a + total_b), 4)

    eval_gt = []
    for gt_item in ground_truth:
        mapped_aid = client_node_map.get(gt_item["asset_id"], gt_item["asset_id"])
        eval_gt.append({**gt_item, "asset_id": mapped_aid})

    report = generate_eval_report(
        seed=seed,
        detected_discrepancies=detected_discrepancies,
        ground_truth=eval_gt,
        mutated_trusts=mutated_trusts,
        clean_trusts=clean_trusts,
        sources_priors=sources_priors,
        learned_means=learned_means,
        hidden_true_values=hidden_true_reliabilities,
        output_dir=out_dir,
    )

    return report


def run_evaluation(
    seed: int | list[int] | None = None,
    output_dir: Path | str | None = None,
) -> dict[str, Any]:
    repo_root = Path(__file__).resolve().parents[3]
    out_dir = Path(output_dir) if output_dir else repo_root / "data" / "lake" / "eval"
    out_dir.mkdir(parents=True, exist_ok=True)

    if isinstance(seed, int):
        return run_single_evaluation(seed=seed, output_dir=out_dir)

    seeds: list[int] = []
    if isinstance(seed, (list, tuple)):
        seeds = list(seed)
    else:
        scenario_cfg_path = repo_root / "config" / "scenarios.yaml"
        if scenario_cfg_path.exists():
            try:
                cfg = yaml.safe_load(scenario_cfg_path.read_text(encoding="utf-8")) or {}
                seeds = cfg.get("seeds", [42, 101, 2024])
            except Exception:
                seeds = [42, 101, 2024]
        else:
            seeds = [42, 101, 2024]

    if not seeds:
        seeds = [42]

    if len(seeds) == 1:
        return run_single_evaluation(seed=seeds[0], output_dir=out_dir)

    seed_reports: list[dict[str, Any]] = []
    for s in seeds:
        r = run_single_evaluation(seed=s, output_dir=out_dir / f"seed_{s}")
        seed_reports.append(r)

    multi_report = generate_multi_seed_eval_report(seed_reports, output_dir=out_dir)
    return multi_report


def main() -> None:
    parser = argparse.ArgumentParser(description="GridTrust make eval / eval-real")
    parser.add_argument("--real", action="store_true", help="Run real-data evaluation (T-73, R-p1-014)")
    parser.add_argument("--seed", type=int, default=None, help="Single random seed")
    parser.add_argument("--seeds", type=str, default=None, help="Comma-separated list of random seeds")
    parser.add_argument("--out", type=str, default=None, help="Output directory")
    args = parser.parse_args()

    if args.real:
        print("Running GridTrust real-data evaluation (T-73)...")
        real_rep = run_real_evaluation(output_dir=args.out or "data/lake/eval")
        print("\n--- Real Evaluation Summary ---")
        print(f"Dataset: {real_rep['dataset']}")
        dp = real_rep["detector_precision"]
        print(f"Detector Precision: {dp['precision']:.1%} ({dp['true_positives']}/{dp['sample_size']})")
        ks = real_rep["ppc_kmz_share"]
        if ks.get("share") is not None:
            ks_str = f"({ks.get('confirmed_within_10m')}/{ks.get('total_poles')})"
            print(f"PPC Grid Poles Confirmed within 10m: {ks['share']:.1%} {ks_str}")
        else:
            print(f"PPC Grid Poles Confirmed within 10m: {ks.get('note', 'not measured')}")
        print("Discrepancy Performance:")
        for kind, metrics in real_rep["discrepancies"]["per_kind"].items():
            p_str = f"{metrics['precision']:.1%}" if metrics.get("precision") is not None else "n/a"
            r_str = f"{metrics['recall']:.1%}" if metrics.get("recall") is not None else "n/a"
            print(f"  {kind:25s}: Precision {p_str}, Recall {r_str}")
        print("-------------------------------\n")
        return

    target_seed: int | list[int] | None = None
    if args.seed is not None:
        target_seed = args.seed
    elif args.seeds is not None:
        target_seed = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]

    print("Running GridTrust evaluation...")
    report = run_evaluation(seed=target_seed, output_dir=args.out)

    print("\n--- Evaluation Summary ---")
    if "seeds" in report:
        print(f"Seeds: {report['seeds']} (Averaged across {report['seed_count']} seeds)")
    else:
        print(f"Seed: {report['seed']}")
    print(f"Trust AUC: {report['trust_auc']:.4f}")
    print(f"Default Prior MAE: {report['reliability']['default_err']:.4f}")
    print(f"Learned Beta MAE:  {report['reliability']['learned_err']:.4f}")
    print("\nPer-kind Performance:")
    for kind, metrics in report["per_kind"].items():
        n_str = f"{metrics['n']}"
        print(
            f"  {kind:25s}: Precision {metrics['precision']:.1%}, Recall {metrics['recall']:.1%} (n={n_str})"
        )
    print("--------------------------\n")


if __name__ == "__main__":
    main()
