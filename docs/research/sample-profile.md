# PPC sample profile (T-01, R-003)

File: `Retea_JT_PTAB_7812.kmz`, marked "DATE FICTIVE" (fictitious data) by PPC. Kept in `data/raw/ppc_sample/` only (gitignored), never committed.
Facts first came from p2's profile on H2's machine (2026-11-14 17:58). Re-profiled on H1's machine on 2026-11-14 19:45 with `gridtrust.ingest.profile` (section "Machine profile"); where the two differ, the machine profile wins.

## Facts
| item | value |
|---|---|
| format | KMZ (KML), not GeoPackage |
| CRS | EPSG:4326 (WGS84), as for all KML; maths in EPSG:3844 |
| transformer posts | 1 (PTAB, 400 kVA) -> 1 zone |
| voltage | LV only; no MV, no substation |
| feeders | 4 (folders "Plecare A".."Plecare D") |
| nodes | 261 LV points in folders "serie 5/6/7": serie 7 = 148 leaf nodes (likely service points), serie 6 = 112 junctions/poles, serie 5 = the rest |
| segments | 264: 161 overhead (LEA) + 22 overhead branches + 81 underground (LES), about 6 km |
| attributes | in the HTML description table of each placemark: `Tip`, `Sectiune`, `Lungime` |
| ids | segment names (`Tronson T-xxx`) repeat per folder: NOT unique; ids must be generated |
| dates | none (`gis_last_update` unknown everywhere -> prior 0.6 per MASTER-PLAN 8.1) |
| clients | none |
| topology | no from/to: must be snapped from geometry (T-11) |
| quirks | LES cables drawn as MultiGeometry of many short dash pieces: rebuild each cable from its first and last piece; the PT sits 8-16 m from the 4 feeder origins with no edge to them |

## Consequences
- Ingest (T-10) reads KML with the stdlib reader `gridtrust/ingest/kml.py`; folder path + `Tip` decide the kind (config/sample_mapping.yaml).
- Topology (T-11) snaps line endpoints to nodes (2 m) and adds a synthetic PT -> feeder-origin link (<= 20 m), flagged `attrs.synthetic_link = true`.
- `gis_last_update`, clients and TechSpec are generated (seeded) and flagged synthetic; the UI shows the label.
- One PT = one zone. A dashboard with one zone is thin, hence the overlay below.

## Go/no-go (D-28): **real sample + fixture overlay**
- The real sample is ingested and shown (ids `N-S-*`, `E-S-*`, zone `Z-N-S-PT-*`): proof that the pipeline runs on PPC's format.
- The fixture town (data/fixtures/mini, 3 zones, MV feeder, clients, documents) is loaded next to it in the same NetworkModel; the scripted demo case (WO-2291 on `E-0451`) stays on the fixture, so p4's generators and the e2e test do not depend on the real file.
- Fallback: `DATA_MODE=fixture` (fixture town alone) if the real file is missing on the demo machine.
- Reversible: switching to "real only" or "fixture only" is a `DATA_MODE` value, not code.

## Machine profile (H1, 2026-11-14 19:45, `uv run python -m gridtrust.ingest.profile data/raw/ppc_sample/Retea_JT_PTAB_7812.kmz`)
530 placemarks in 8 folders. Sample values (node and post codes) are left out of this document on purpose.

| folder (KML path) | features | geometry | fields (null rate 0% for all) |
|---|---|---|---|
| Rețea JT / Rețea JT aeriană – conductor/cablu aerian (161 tronsoane, 3.94 km) | 161 | LineString | Tronson (unique per folder), Tip, Secțiune (6 values, e.g. TYIR 3x70+54,6 OL-Al), Lungime ("22.7 m") |
| Rețea JT / Rețea JT aeriană – ramuri aeriene (22 tronsoane, 0.72 km) | 22 | LineString | same 4 fields |
| Rețea JT / Rețea JT subterană – cablu (81 tronsoane, 1.40 km) | 81 | MultiGeometry of 2-65 dash pieces | same 4 fields (Secțiune e.g. ACYAbY 3x95+50) |
| Echipamente și noduri / Post de transformare (1) | 1 | Point | Cod post, Denumire (PTAB 7812), Putere instalată (1 x 400 kVA), Tip |
| Echipamente și noduri / Nod de origine plecare JT (4) | 4 | Point | Cod nod, Plecare JT (A-D), Tip |
| Echipamente și noduri / Nod JT serie 5 (1) | 1 | Point | Cod nod, Tip |
| Echipamente și noduri / Nod JT serie 6 (112) | 112 | Point | Cod nod (unique), Tip |
| Echipamente și noduri / Nod JT serie 7 (148) | 148 | Point | Cod nod (unique), Tip |

Differences from the first description: feeders are 4 "Nod de origine plecare JT" points with attribute `Plecare JT`, not "Plecare A-D" folders; folder names end with a count; the section field is `Secțiune` (with ț); lengths carry units. No date field anywhere (confirmed).

## Ingest result on the real file (T-10, `python -m gridtrust.ingest --mode sample`)
- Nodes 269: 1 transformer_post (PTAB 7812), 4 switch (feeder origins A-D), 116 pole (serie 5/6 + snapped junctions), 148 service_point (serie 7). Edges 276: 183 overhead_line, 93 underground_cable (81 LES rebuilt from dash pieces + 4 synthetic PT -> feeder-origin links + the rest).
- Topology report (`python -m gridtrust.network.topology`): 1 connected component of 269 nodes, 0 orphans, 0 broken edges, 3 dangles, 8 LV loops (to review: snapping artefacts or real ties), every LV asset in the PT's zone.
- Synthetic enrichment: 148 clients (C-S-*), 10 TechSpecs, gis_last_update, all flagged.
- In `make demo-data` the real network is loaded next to the fixture town (overlay): 4 zones; the real zone is `Z-N-S-PT-0001`.
