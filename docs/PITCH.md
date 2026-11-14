# Pitch outline (3 minutes spoken + 60-second demo). Draft I-1; refined in I-4.

## 1. Problem (30 s)
- Field changes get lost between the crew, the paperwork and data entry. The GIS slowly drifts from the real network.
- Who is hurt: dispatch and planners route crews and connect new clients against a map they cannot trust. One wrong cable route costs a dig in the wrong place or a new prosumer connected to an overloaded post.
- Nobody can say today "how much can I trust this section".

## 2. Solution (30 s)
- GridTrust sits beside the existing GIS (no replacement). It reads signals PPC already has: closed work orders, ATR/PIF connection files, smart meters, field reports, street-level imagery.
- Output: a trust score with provenance for every asset and every transformer zone, plus correction proposals.
- ANRE-friendly: the AI only proposes; a human approves; every decision is in a tamper-evident log; export is a GeoJSON change set for the GIS team.

## 3. Demo (60 s)
See docs/DEMO.md.

## 4. How it works (40 s)
```
GIS sample -> network model + topology + zones
evidence -> one Observation schema -> matcher -> discrepancies
trust = prior x evidence (log-odds, decayed by age, weighted by learned source reliability)
human decision -> Beta update of source reliability -> re-score
```
- Trust math: MASTER-PLAN section 8.1, weights in config/trust.yaml.

## 5. Real vs synthetic (20 s), say it plainly
- Real: the PPC GIS sample (if the go/no-go in T-01 says so), all the code paths.
- Synthetic, labelled in the UI: evidence streams, generated from injected changes so we can measure precision/recall (`make eval`). Numbers on slides come only from `make eval` output.

## 6. What is next (20 s)
- Plug in real WFM work orders and the AMI meter feed; pilot on one locality; field app for crews.

TODO verify: every number and claim above against `make eval` and the running demo before I-4.
