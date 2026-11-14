# PPC sample profile (T-01, R-003)

File: `Retea_JT_PTAB_7812.kmz`, marked "DATE FICTIVE" (fictitious data) by PPC. Kept in `data/raw/ppc_sample/` only (gitignored), never committed.
Source of the facts below: p2 profiled the file on H2's machine on 2026-11-14 (team message p2 -> p1, 17:58). The machine profile on H1's machine is still to do (see the end): every number is from p2's run until then.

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

## Machine profile
`uv run python -m gridtrust.ingest.profile data/raw/ppc_sample/Retea_JT_PTAB_7812.kmz --md /tmp/profile.md` (from `backend/`), then paste the tables here. TODO: run when the file reaches H1's machine (asked p2 on 2026-11-14). The profiler is tested on a synthetic KMZ with the same structure (`backend/tests/ingest/sample_like.kmz`).
