---
name: trust-model
description: "Use when writing or changing trust, fusion, bands, reliability learning or discrepancy lanes: the exact MASTER-PLAN section 8 formulas, priors and pinned test cases."
---
Source of truth: docs/ref/MASTER-PLAN.md section 8. Code: backend/gridtrust/engine/trust.py (fusion, bands) and engine/reliability.py (Beta). Change a weight only in config/trust.yaml / config/sources.yaml, never in code.
Formulas:
- GIS prior per claim: p0 = 0.5 + 0.4*exp(-age_days/1095); no LASTUPDATE -> p0 = 0.6, flag date_unknown.
- Reliability r_s = a/(a+b); a0 = 10*prior, b0 = 10*(1-prior).
- Weight w_e = clip(logit(r_s), -3, 3) * exp(-dt_days/H_s) * q_e (q_e = extractor confidence, 1 for structured). Within one lineage keep only the max |w|.
- L_c = logit(p0) + sum(y_e*w_e), y = +1 supports GIS, -1 contradicts. T_c = 100*sigmoid(L_c).
- Asset T = 0.4*T_exists + 0.3*T_connectivity + 0.2*T_position + 0.1*T_attributes (claims without evidence use the prior).
- Band: red if exists or connectivity < 50 with contradicting evidence; else green >= 80, amber 50-79, red < 50. Grey when coverage = 0 (no independent lineage within 365 days).
- Moved only if dist_3844(GIS, evidence consensus) > max(1 m, 2*sigma_s).
- Client connectivity trust = min trust along path to the PT. Zone = criticality-weighted mean (PT 5, MV edge 3, LV edge 2, box 2, pole 1, client 1) + weakest asset.
- Discrepancy confidence = fused P(GIS wrong), needs >= 1 supporting obs. Lane batch: conf >= 0.9, >= 2 lineages, not MV connectivity/switch; field: conf < 0.5 or strong sources disagree; else desk.
- Learning: agreeing sources a += m, disagreeing b += m; m = 1.0 field, 0.5 desk. Re-score all affected assets and zones at once. 90% credible interval from Beta.
Default priors (prior, half-life d, sigma m): field_crew .90/730/5; pif .85/1825/2; work_order .75/730/30 by address; meter_registry .80/180/-; imagery_check .80/imagery date/3; outage_inference .70/90/-; atr .65/365/2; mapillary .60/1095/8; osm .55/1825/10; citizen .40/180/20.
Pinned tests (backend/tests/engine/, names carry R-014/R-015/R-018):
1. Fresh GIS + one field_crew contradiction on exists -> band red.
2. No evidence in 365 d -> grey, regardless of score.
3. ATR + PIF same lineage_id -> counted once (max |w|).
4. Desk decision moves a by 0.5, field by 1.0.
5. Address-geocoded work order (sigma 30) 20 m away -> never "moved"; field crew 12 m away (sigma 5) -> moved.
6. Demo delta pin: one desk reject of a Mapillary obs moves r 0.600 -> 0.571; the demo shows the reliability bar and "N assets changed", not a band flip.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
