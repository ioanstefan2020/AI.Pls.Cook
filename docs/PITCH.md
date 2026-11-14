# Pitch outline (3 minutes spoken + 60-90 second demo). I-4 (2026-11-14): rewritten for round 2 (docs/ROUND2.md). Final pass in I-5/I-6.

## 1. Problem (30 s)
- Field changes get lost between the crew, the paperwork and data entry. The GIS slowly drifts from the real network.
- Who is hurt: dispatch and planners route crews and connect new clients against a map they cannot trust. One wrong cable route costs a dig in the wrong place or a new prosumer connected to an overloaded post.
- Nobody can say today "how much can I trust this section".

## 2. Solution (30 s)
- GridTrust sits beside the existing GIS (no replacement). It looks at the street: real street-level imagery (Mapillary, open licence) and our own phone photos; a detector finds poles, pole transformers, street lights and boxes; detections from several photos are triangulated into an "as-observed" map.
- Upload any GIS file (KMZ, KML, GeoJSON, e.g. PPC's own PTAB 7812 KMZ): GridTrust compares it against what the cameras saw and shows every difference (missing, ghost, moved, attribute), a trust level per asset and zone, and the route for a crew to check it.
- Humans look before they decide: the detection photo with the box, and Google Street View at the same spot (embedded, never downloaded or analysed).
- Output: a trust score with provenance for every asset and every transformer zone, plus correction proposals.
- ANRE-friendly: the AI only proposes; a human approves; every decision is in a tamper-evident log; export is a GeoJSON change set for the GIS team.

## 3. Demo (60 s)
See docs/DEMO.md.

## 4. How it works (40 s)
```
Mapillary images + own photos -> detector (boxes) -> triangulation -> detected assets ("as-observed" map)
uploaded GIS file (kmz/kml/geojson) -> active dataset (network model, raw attributes kept)
detections -> Observations (exists / absent only where a camera looked / has_transformer) -> matcher -> discrepancies
trust = prior x evidence (log-odds, decayed by age, weighted by learned source reliability)
human decision -> Beta update of source reliability -> re-score
```
- Trust math: MASTER-PLAN section 8.1, weights in config/trust.yaml.

## 5. Real vs synthetic (20 s), say it plainly
- Real: the imagery (Mapillary, PPC PTAB 7812 area: 2396 images, 212 utility-pole and 132 street-light features counted 2026-11-14, D-51), our detections, the PPC KMZ, routes on OpenStreetMap roads.
- Constructed: the "legacy" GIS file is the as-observed map with documented edits (moved, deleted, ghost, attribute), so `make eval-real` can score us against known truth. Say so.
- Round 1 numbers below are on synthetic evidence. Round 2: `make eval-real` exists but its numbers are NOT valid yet (scored outside the engine, hard-coded cases; docs/DEMO.md known gaps). Use no round 2 percentage on a slide until it scores the engine's own discrepancies.

## 6. What is next (20 s)
- Plug in real WFM work orders and the AMI meter feed (the round 1 engine already fuses them); drive a camera on PPC's own crew vehicles instead of relying on public imagery; pilot on one locality.

## Round 1 measured numbers (from `make eval`, run by p1 on 2026-11-14 18:43; synthetic evidence, seeds 42, 101, 2024)
| change type | precision | recall | n |
|---|---|---|---|
| moved | 100.0% | 86.7% | 10 |
| missing_in_gis | 80.6% | 100.0% | 11 |
| ghost_in_gis | 100.0% | 90.0% | 10 |
| attribute_mismatch | 100.0% | 90.9% | 11 |
| connectivity_mismatch | 100.0% | 80.0% | 10 |

Trust AUC (mutated vs clean assets): 0.8768. Source reliability error: default priors MAE 0.0683 -> learned Beta MAE 0.0105.
Say "on synthetic evidence with known ground truth". `stale` is not in the eval yet. Re-run `make eval` before the pitch; replace these numbers if they change.

TODO verify (I-5/I-6): every claim in sections 2-5 against `make demo-real`; nothing about detections goes on a slide until H2 has eyeballed them.
