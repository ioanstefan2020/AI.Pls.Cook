---
name: trust-model
description: "Use when writing or changing trust, fusion, bands, reliability learning or discrepancy lanes: the exact MASTER-PLAN section 8 formulas, priors and pinned test cases."
---
Source of truth: docs/ref/MASTER-PLAN.md section 8 AS AMENDED by section 8.1 (2026-11-14); 8.1 wins. Code: backend/gridtrust/engine/trust.py (fusion, bands) and engine/reliability.py (Beta). Change a weight only in config/trust.yaml / config/sources.yaml, never in code.
Formulas:
- GIS prior per claim: p0 = 0.5 + 0.4*exp(-age_days/1095); no LASTUPDATE -> p0 = 0.6, flag date_unknown.
- Reliability r_s = a/(a+b); a0 = 10*prior, b0 = 10*(1-prior).
- Weight w_e = clip(logit(r_s), 0, 3) * exp(-dt_days/H_s) * q_e (never negative: r <= 0.5 means weight 0) (q_e = extractor confidence, 1 for structured). Within one lineage keep only the max |w|.
- L_c = logit(p0) + sum(y_e*w_e), y = +1 supports GIS, -1 contradicts. T_c = 100*sigmoid(L_c).
- Asset T = 0.4*T_exists + 0.3*T_connectivity + 0.2*T_position + 0.1*T_attributes (claims without evidence use the prior).
- Band: red if exists or connectivity <= 50 (rounded to 1 decimal) with contradicting evidence; else green >= 80, amber 50-79, red < 50. Grey when coverage = 0 (no independent lineage within 365 days).
- Moved only if dist_3844(GIS, consensus) > max(1 m, 2*sigma_eff). Consensus = the active position observation with the largest w_e; sigma_eff = its own position_sigma_m, else the source's.
- Client connectivity trust = min trust along path to the PT. Zone = criticality-weighted mean (PT 5, MV edge 3, LV edge 2, box 2, pole 1, client 1) + weakest asset.
- Discrepancy confidence = fused P(GIS wrong), needs >= 1 supporting obs. Lane batch: conf >= 0.9, >= 2 lineages, not MV connectivity/switch; field: conf < 0.5 or strong sources disagree; else desk.
- Learning: agreeing sources a += m, disagreeing b += m; m = 1.0 field, 0.5 desk. Re-score all affected assets and zones at once. 90% credible interval from Beta.
- Decision effects (8.1 item 4): approve -> working model adopts the change, claim p0 := 0.90 from decision time, supporting obs status accepted (y=+1), trust RISES; reject -> supporting obs status refuted (out of fusion and coverage), field reject also re-bases p0 := 0.90; field_check -> no Beta update.
- Coverage = distinct lineage_id among active obs within 365 d. missing_in_gis prior p0 = 0.60. stale = gis age > stale_days (1825) and coverage 0, lane field, no supporting obs needed. Strong disagreement = opposite y, both w >= 1.0. Lane thresholds live in config/trust.yaml.
Default priors (prior, half-life d, sigma m): field_crew .90/730/5; pif .85/1825/2; work_order .75/730/30 by address; meter_registry .80/180/-; imagery_check .80/imagery date/3; outage_inference .70/90/-; atr .65/365/2; mapillary .60/1095/8; osm .55/1825/10; citizen .40/180/20.
Pinned tests (backend/tests/engine/, names carry R-014/R-015/R-018):
1. GIS edited today + one field_crew contradiction on exists observed today -> T_exists = 50.0 -> band red (inclusive boundary).
2. No evidence in 365 d -> grey, regardless of score.
3. ATR + PIF same lineage_id -> counted once (max |w|).
4. Desk decision moves a by 0.5, field by 1.0.
5. Address-geocoded work order (sigma 30) 20 m away -> never "moved"; field crew 12 m away (sigma 5) -> moved.
7. Approve pin: 2019 GIS cable, work order (asset-linked, sigma 3) + ATR contradict position -> T_position about 19; after a desk approve T_position > 80 and work_order r 0.750 -> 0.762.
8. Weight floor: Mapillary after 5 desk rejects (r = 0.480) has w = 0; a supporting Mapillary obs then changes nothing.
6. Demo delta pin: one desk reject of a Mapillary obs moves r 0.600 -> 0.571; the demo shows the reliability bar and "N assets changed", not a band flip.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
