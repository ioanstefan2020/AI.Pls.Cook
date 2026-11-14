---
name: scenario-factory
description: "Use when working on scenarios, mutations, evidence generators, ground truth or make eval: the 7 mutation kinds, seeds, truth format, noise knobs, scoring, hidden true reliabilities."
---
Purpose: prove the engine works (MASTER-PLAN D10). Mutations go on a copy of the real sample (or the fixture), never the original.
Mutation kinds (seeded, config/scenarios.yaml): move (5-30 m), insert_pole (145 -> 145A), lea_to_les, new_prosumer_branch, removed_asset, client_moved_pt, attribute_change (incl. TechSpec).
Expected discrepancy per kind: move -> moved; insert_pole / new_prosumer_branch -> missing_in_gis; removed_asset -> ghost_in_gis; client_moved_pt -> connectivity_mismatch; lea_to_les / attribute_change -> attribute_mismatch.
Output: truth network (contract format) + data/lake/scenarios/<seed>/ground_truth.json: [{mutation_id, kind, asset_id, expected_discrepancy_kind, before, after}].
Generators (sources/generators/) read the TRUTH network and emit bronze docs + silver Observations with per-source noise knobs: p_detect, p_false_positive, position_noise_m, delay_days, text templates (Romanian for work orders, ATR/PIF). Every generated source is synthetic: true.
Hidden true reliabilities: config/scenarios.yaml has true_reliability per source that differ from config/sources.yaml priors (e.g. mapillary true 0.40 vs prior 0.60). The generator uses the true values; the engine only ever sees the priors. Otherwise the eval is circular.
Never read ground_truth.json or scenarios.yaml true values inside backend/gridtrust/engine/** or lake/**. Only evaluation/** reads them.
make eval: runs scenario -> generators -> engine -> simulated reviewer decisions from truth, then writes data/lake/eval/report.json + .md and serves it at /api/eval:
- precision/recall per discrepancy kind (match on asset_id + kind),
- trust AUC: mutated vs clean assets,
- learned vs default reliability distance to the hidden true values.
Use its own database `gridtrust_eval` on the same Postgres server (DATABASE_URL with the db name swapped), never the server's `gridtrust` database. Same seed -> same numbers (test it). Only printed numbers go in the pitch.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
