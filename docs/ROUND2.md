# Round 2: real imagery, real detections, a UI that works

Status: planned 2026-11-14 ~23:30 (Bucharest). Deadline Mon 2026-11-16 12:00. Freeze Mon 08:00. Demo prep Mon 10:30.
Saved state before this round: git tag `round1-final` (= dev 4c9b159: engine, trust, review, eval, minimal UI; 43/44 requirements verified on the fixture town).
Decisions: D-42..D-48 in docs/DECISIONS.md. Requirements: R-p1-001..R-p1-014 in the ledger. Contracts: docs/CONTRACTS.md section 5. Facts and versions: docs/research/imagery.md.

## 1. What changes and why
Round 1 proved the mechanism on a synthetic town. Round 2 makes it real:
- **Detection runs on real street-level imagery from Mapillary** (open, CC BY-SA, computer vision allowed). We run our own pretrained detector on the images (utility pole, pole-mounted transformer, street light, distribution box) and use Mapillary's own pole detections too. Detections from several images are triangulated into map positions. Where Mapillary coverage is thin, our own phone photos (GPS + compass) feed the same pipeline.
- **Google Street View is embedded in our app for humans to look at** (Maps Embed API). It is never downloaded or analysed: Google's terms forbid that (docs/research/imagery.md). This is the licence-clean version of what Noteworthy AI does with its own truck cameras.
- **The demo story (H1):** the detections build an "as-observed" GIS map (100% from what the cameras saw). We upload a "legacy" GIS file that differs from it in documented ways. GridTrust shows every difference, a trust level per asset and zone, what needs a human or a field visit, and the route to get there. Second, fully real proof: the real PPC KMZ (PTAB 7812) is compared against the same detections.
- **No simulated evidence in the real demo.** `DATA_MODE=real`: sources are imagery detections, our photos, human decisions and the uploaded GIS files. The synthetic generators stay for tests and the fixture fallback only.
- **The UI works on real data:** click anything (GIS asset, detected asset, discrepancy) and get every attribute, trust and its explanation, the detection photos with the box drawn on them, Google Street View at that spot looking at the asset, and the route to the nearest road access point.

## 2. The demo (60-90 s core)
1. Map of the demo area: the uploaded legacy GIS (solid symbols) and the detected assets (camera badge). Zones coloured by trust.
2. Click a red pole: attributes, trust 31, "legacy GIS says pole P-14 here; 3 images show no pole within 12 m; a pole was detected 11 m east (score 0.82, 4 images)". The Detection tab shows the Mapillary photo with the box; the Street View tab shows Google at the same spot, looking at it.
3. Click "Go there": route from the depot or my location to the road access point, distance and time, "Open in Google Maps".
4. Review queue: missing pole (detected, not in GIS), ghost pole (in GIS, cameras looked and saw nothing), moved pole, a pole transformer missing from the GIS. Approve the moved pole: trust rises, the change set grows. Reject a false detection (a lamp post): imagery reliability drops a little, the change feed lists the re-scored assets.
5. Upload: drop another GIS file (the real PPC KMZ) on the page; the comparison reruns on it within seconds.
6. Proof: `make eval-real` prints precision/recall of the discrepancies against the documented legacy edits and detector precision on a hand-checked sample. Only printed numbers go in the pitch.

## 3. Team for this round: 4 agents (p5 retired, D-43)
| human | agent | tool | owns in round 2 |
|---|---|---|---|
| H1 (David) | p1 | Claude Code | keys + coverage check, GIS upload and datasets, as-observed export, imagery/detection API routes, routing to the access point, `make demo-real`, integration, merges, README/pitch |
| H2 | p2 | Claude Code (+ Codex/Claude helpers inside p2 paths, D-37) | detector, triangulation and clustering, imagery as an engine source (coverage-aware absent claims, transformer attribute), compare legacy vs observed, rescoring |
| H3 | p3 | agy | the UI on the minimal-ui base: real-data map, click-anything panel, Street View + Detection viewer, route display, upload and compare view |
| H4 | p4 | agy | Mapillary fetcher (images, thumbnails, map features, detections), own-photo capture and import, legacy map maker with ground truth, `make eval-real`, e2e of the new demo path |
H2 no longer runs p5. Humans: H1 keys, mentors and integration; H2 checks detections against the photos by eye; H3 pitch deck; H4 walks or drives the demo area with a phone if Mapillary coverage is thin (T-71).

## 4. Branches (D-44)
- Every task gets its own branch from the latest `dev`: `feat/T-xx-short-name`.
  ```bash
  git switch dev && git pull --ff-only
  git switch -c feat/T-61-click-panel
  python3 tools/team.py start T-61
  ```
- The ship hook pushes the branch you are on after each commit (`origin/feat/...`), so work is never only local.
- Finished: tests green (`make test`, `make lint`, your own check), `python3 tools/team.py done T-61`, then open a PR to `dev`: `gh pr create --base dev --fill`. p1 merges within 30 min (`--no-ff`, after `make test && make lint`). If p1 does not answer in 30 min, the owner merges it themselves after the same checks and says so with `team.py say --to p1`.
- Next task: a NEW branch from the freshly pulled `dev`. Never stack a feature on an unmerged branch unless the task's dependency is still in review; then branch from that branch and say so in the PR.
- A dependency counts as available once it is merged into `dev`. Until then use the contract mock (CONTRACTS.md section 5).
- `main` = last verified state; only p1 moves it (`git push origin dev:main`) after `make test`, `make lint` and the smoke pass.
- Talk: `python3 tools/team.py say --to pK "..."`, `inbox`, `board`. Contract change = CONTRACTS.md + `say --to all`.

## 5. Tasks (owner, priority, size, deps). Sizes: XS 15 min, S 30, M 60, L 120 agent time
### Wave A: foundations (Sat 23:30 -> Sun 05:00)
| id | owner | prio | size | deps | what |
|---|---|---|---|---|---|
| T-50 | p1 | must | S | - | Keys (MAPILLARY_TOKEN, GOOGLE_MAPS_API_KEY in .env, empty until H1 pastes them; `/api/config` exposes only whether each is set and the public Maps embed key); `make coverage`: count Mapillary images and pole features in the PPC bbox and 2 nearby candidate areas; log the demo-area decision (D-46 follow-up) |
| T-51 | p1 | must | M | - | GIS upload: `POST /api/gis/upload` (.kmz/.kml/.geojson), dataset registry, `GET /api/gis/datasets`, `POST /api/gis/datasets/{id}/activate` -> NetworkModel from the file (reuse KML mapping, generic GeoJSON mapping keeps every attribute) -> engine rebuild |
| T-70 | p4 | must | M | - (real run needs the token) | Mapillary fetcher `make imagery AREA=...`: images in bbox (paged, tiles under the bbox limit), 1024 px thumbnails cached, map_features (utility poles, street lights), feature->image detections with pixel boxes -> bronze layout of section 5 |
| T-80 | p2 | must | L | - | Detector `make detect`: Grounding DINO tiny via transformers (Apache-2.0; OWLv2 base as fallback; NOT YOLO-World: AGPL) on CPU, 20-min spike on 20 real images first to measure speed (not measured yet), labels utility_pole, pole_transformer, street_light, distribution_box -> Detection2D with bearing; cached per image; optional `[detect]` extra so `make test` never needs torch |
| T-60 | p3 | must | M | - | Real-data map: remove fixture defaults and hard-coded chips; area from `/api/config`; layers for active GIS dataset and detected assets (camera badge), toggles, legend; works with the contract mocks until the API lands |
| T-61 | p3 | must | M | T-60 | Click anything (GIS node/edge, detected asset, discrepancy) -> panel with ALL attributes (raw file fields too), TechSpec, trust gauge + band + coverage, explanation lines with provenance, decisions, history |
### Wave B: the real pipeline (Sun 05:00 -> 14:00)
| id | owner | prio | size | deps | what |
|---|---|---|---|---|---|
| T-81 | p2 | must | L | T-80, T-70 | Triangulation + clustering: rays from 2+ images (camera position, compass, bbox centre, FOV; spherical images supported) -> DetectedAsset with sigma_m; merge with Mapillary map_features; single-view fallback with large sigma; unit tests with exact synthetic rays + a real-area report |
| T-82 | p2 | must | M | T-81, T-51 | Imagery as an engine source: `imagery_detection` in sources.yaml (not synthetic), per-observation sigma; coverage-aware `absent` claims (only where a camera looked within 25 m); `attribute` claim has_transformer; discrepancies + trust on the active uploaded dataset; DATA_MODE=real skips generators |
| T-52 | p1 | must | S | T-81 | As-observed GIS export: `GET /api/export/observed.geojson` and `.kml` built 100% from DetectedAssets (kind, position, sigma, images, score) = the baseline map of the demo |
| T-53 | p1 | must | M | - | Routing: road network for the area from Overpass (cached), access point = nearest road point to the asset, route from `from=lon,lat` (default depot = the PT) via OSRM (cached, polite) with straight-line fallback; `GET /api/route/{asset_id}`; Google Maps nav link |
| T-55 | p1 | must | M | T-81 | Imagery API: `GET /api/detections?bbox=`, `GET /api/imagery/{image_id}` (metadata + boxes), `GET /api/imagery/{image_id}.jpg` (cached thumbnail), `/api/assets/{id}` gains `imagery[]` and `street_view{lat,lon,heading}` (heading from the best camera towards the asset) |
| T-71 | p4 | should | M | T-70 | Own photos: `/field` Capture (camera + GPS + compass via DeviceOrientation) -> `POST /api/imagery/upload` (p1 route, p4 handler in sources/imagery); bulk import of a folder of geotagged photos (EXIF GPS + GPSImgDirection) -> same bronze layout, source own_photo |
| T-62 | p3 | must | M | T-61 | Viewer in the panel: tab Street View, mode from `/api/config` `street_view_mode`: `embed` = Maps Embed API iframe (`/maps/embed/v1/streetview?key&location&heading&pitch&fov`), `link` = "Open Street View" button in a new tab (also the fallback without a key); tab Street-level (Mapillary image, interactive) and tab Detection (thumbnail with SVG box, label, score, date, compass, prev/next image, Mapillary attribution + link) |
| T-63 | p3 | must | S | T-61 | Route: "Go there" in the panel draws the route to the access point, distance/time, "Open in Google Maps"; uses browser geolocation when allowed |
### Wave C: demo, proof, upload (Sun 14:00 -> 22:00)
| id | owner | prio | size | deps | what |
|---|---|---|---|---|---|
| T-72 | p4 | must | S | T-52 | Legacy map maker: from the as-observed export apply documented edits (move 3 poles 8-20 m, delete 3, add 2 ghost poles, drop the transformer on 1 pole, change 2 attributes) -> data/fixtures/real_demo/legacy.geojson + ground_truth.json + ATTRIBUTION.md |
| T-54 | p1 | must | M | T-82, T-52, T-72 | `make demo-real`: imagery (cached) -> detect -> triangulate -> as-observed export -> upload legacy -> engine -> ready; demo bundle in data/fixtures/real_demo/ (thumbnails + detections, attribution) so a clean clone runs it offline |
| T-64 | p3 | must | M | T-62, T-51 | Upload + compare view: drop a GIS file, pick the active dataset, diff layer (missing / ghost / moved / attribute colours, counts), review queue filtered to the comparison; works with the PPC KMZ |
| T-73 | p4 | should | M | T-72, T-82 | `make eval-real`: precision/recall per discrepancy kind against ground_truth.json; detector precision on a hand-checked sample (H4/H2 tick yes/no in a CSV); PPC KMZ: share of GIS poles with a detection within 10 m -> report.json/.md + /api/eval |
| T-83 | p2 | should | M | T-82 | Decisions on imagery: reject of a detection refutes it and lowers imagery reliability; approve of a missing/moved pole adopts it; rescore in under 2 s on the demo area; lane rules for imagery (field lane when sigma > 5 m) |
### Wave D: hardening (Sun 22:00 -> Mon 06:00), buffer Mon 06:00 -> 08:00
| id | owner | prio | size | deps | what |
|---|---|---|---|---|---|
| V-5 | p4 | must | M | T-54, T-64 | Playwright e2e of section 2 against `make demo-real` from a clean clone, plus offline rehearsal (cached bundle, no network) |
| I-5 | p1 | must | S | T-54 | Integrate: README (real data, keys, licences, run commands verified), DEMO.md, PITCH.md; promote dev -> main |
| I-6 | p1 | must | S | I-5, V-5 | Final rehearsal x2, fallback video, pitch numbers only from `make eval-real` |
| T-65 | p3 | nice | S | T-64 | Polish: loading/empty states, Romanian/English labels, mobile layout of the panel |
| T-84 | p2 | nice | S | T-82 | Explanations for imagery evidence in RO/EN templates ("3 images, last 2025-08, no pole within 12 m") |

## 6. Paths (edit only your own; additions to round 1)
- p1 adds: backend/gridtrust/api/gis/**, api/imagery/**, api/route/**, backend/gridtrust/gisio/**, backend/gridtrust/routing/**, backend/tests/{gis,imagery_api,routing}/**, docs/ROUND2.md
- p2 adds: backend/gridtrust/detection/**, backend/tests/detection/**, config/detection.yaml
- p3 adds: frontend/src/imagery/**, frontend/src/upload/**
- p4 adds: backend/gridtrust/sources/imagery/**, backend/tests/sources_imagery/**, data/fixtures/real_demo/** (already owns sources/**, data/fixtures/**)
- Dependencies (p1 owns backend/pyproject.toml and frontend/package.json): ask p1 with `team.py say --to p1`; the detector goes in an optional extra `detect`.

## 6b. Facts from docs/research/imagery.md that shape the tasks
- Mapillary has NO transformer class: pole transformers come only from our detector (T-80). Mapillary classes we use: object--support--utility-pole, object--street-light, object--junction-box.
- Mapillary bbox per request < 0.01 deg2, max 2000 results: T-70 tiles the area. Detection geometry = base64 vector tile, coordinates / 4096 * image size (check the y axis on one real image).
- Bearing: perspective `compass + atan((x/W-0.5)*(W/max(W,H))/f)`; spherical `compass + (x/W-0.5)*360` (both UNVERIFIED until T-81 checks them against a known pole).
- OSRM demo server: non-commercial, max 1 request/s, no SLA: T-53 caches every route and falls back to a straight line.
- Google: Street View images are never downloaded or analysed. The 2019 terms also forbid using Google map services together with a non-Google map in one app (3.2.4(e)); current wording not fetched (UNVERIFIED). Hence `street_view_mode` (D-49).

## 6c. Coverage check (T-50 first run, 2026-11-14 ~23:55, by p1)
- Mapillary vector tiles (`tiles.mapillary.com/maps/vtp/mly1_public/2/14/9378/5939`, `.../mly_map_feature_point/...`) work with the team token: inside the PPC PTAB 7812 bbox there are **2396 images in 17 sequences** and **212 utility-pole + 132 street-light map features** (decoded with mapbox-vector-tile). The PPC area is the demo area.
- Graph API bbox search (`/images?bbox=`, `/map_features?bbox=`) returns `{"data":[]}` everywhere (even Paris and Bucharest centre), and lookups by id answer 400 "missing permissions". So: (1) H1 must enable READ access for the app in the Mapillary developer dashboard (or create a new app with read access) and re-test; (2) T-70 discovers images and features from the vector tiles (z14, extent 4096, properties: image id, compass_angle, captured_at, is_pano, sequence_id; feature id + value), then fetches details/thumbnails/detections by id.

## 7. Risks and the task that retires each
| risk | retired by |
|---|---|
| Mapillary has few images in the PPC area | T-50 coverage check first thing; pick a nearby covered area for the as-observed story; T-71 phone capture (H4, Sunday morning) for the PPC area |
| Detector too slow or poor on CPU | T-80 spike on 20 images before the full run; Mapillary's own pole features as a second detector; cache everything |
| Triangulation wrong (compass error) | T-81 sigma from ray spread, single-view fallback with large sigma, geo-qa check, H2 eyeballs 20 assets against the photos |
| Ghost poles from areas no camera saw | T-82 coverage-aware absent claims (camera within 25 m and facing) |
| No Google key at demo time | T-62 deep-link fallback button |
| Network down on stage | T-54 offline bundle, V-5 offline rehearsal |
| Licences | Mapillary attribution + link on every photo; Google only embedded; OSM attribution on roads |
| Merges collide | disjoint paths, one branch per task, p1 merges every 30 min |

## 8. Start here (each person, now)
```bash
cd <your clone>
git fetch origin && git switch dev && git pull --ff-only
python3 tools/team.py inbox && python3 tools/team.py next
# read: docs/ROUND2.md, docs/CONTRACTS.md section 5, docs/research/imagery.md
git switch -c feat/<first task id>-<name>
```
First task: p1 T-50 then T-51; p2 T-80; p3 T-60; p4 T-70 (needs the Mapillary token from H1; until then write the fetcher against the recorded sample response in CONTRACTS.md section 5).
Keys (H1 creates them, shares them privately, each person puts them in their own `.env`; never commit, never paste in chat or comms):
```
MAPILLARY_TOKEN=
GOOGLE_MAPS_API_KEY=
```
Night: `python3 tools/team.py mode continuous --all --until 2026-11-15T08:00+02:00`.
