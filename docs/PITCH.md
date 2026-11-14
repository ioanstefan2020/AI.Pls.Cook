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
- Round 1 numbers below are on synthetic evidence. Round 2 numbers come only from `make eval-real` (section below), which scores the engine's own output.

## 6. What is next (20 s)
- Plug in real WFM work orders and the AMI meter feed (the round 1 engine already fuses them); drive a camera on PPC's own crew vehicles instead of relying on public imagery; pilot on one locality.

## Round 2 measured numbers (`make eval-real`, p1, 2026-11-15 ~01:10; engine output on the documented legacy edits)
| what | result | say it like this |
|---|---|---|
| moved poles | 2 of 3 found, 0 false alarms | "two of three moved poles flagged, no false alarm" |
| poles missing from the GIS | 2 of 3 found, 0 false alarms | same |
| ghost poles (in GIS, not on the street) | 0 of 2 | "only where a camera actually passed; these two were off the camera route" |
| attribute edits (material, voltage, transformer) | 0 of 3 | "not visible to the detector yet; that is what our own photos and field checks are for" |
| detector precision, hand-checked sample | 93.3% (28/30) | only if H2/H4 confirm they ticked detector_sample.csv by eye |
| real PPC KMZ (116 poles) confirmed by a detection within 10 m | 11 of the 13 poles on the camera route (84.6%); 9.5% of all, because public imagery covers one road | "where a camera drove, 11 of 13 PPC poles are confirmed within 10 m" |
The legacy file is constructed (as-observed map + documented edits); say so. n is small (3/3/2/3): no percentages on slides for the discrepancy kinds, use counts.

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
