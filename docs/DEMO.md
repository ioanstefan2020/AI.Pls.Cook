# 60-second demo and schedule

Demo script: docs/PLAN.md "60-second demo" (owner p1; I-1..I-4 refine it; p5 automates it in tests/e2e).
Fallback: fixture town (data/fixtures/mini) + LLM_MODE=replay + recorded video (I-4), blank basemap if offline.

## Schedule (Europe/Bucharest, deadline Mon 2026-11-16 12:00)
| when | phase | must be true at the end |
|---|---|---|
| Sat 19:00-20:00 | kickoff (this session) | plan committed and pushed, everyone cloned |
| Sat 20:00-23:00 | wave 0: skeleton, contracts, mocks | `make dev` runs; mocks per CONTRACTS.md; fixture town committed; V-1 e2e skeleton |
| Sat 23:00 | go/no-go on the real sample (end of T-01) | decision logged: real / real + fixture overlay / fixture town |
| Sun 00:00 | walking skeleton (H+4) | fixture town on the map with fake trust colours via `make demo` |
| Sat 23:00-Sun 10:00 | wave 1: parallel core (agents continuous overnight) | ingest, graph, zones, lake, matcher, trust, map layers, panels, heatmap, scenarios, generators |
| Sun 10:00-22:00 | wave 2: integration + SHOULD | review loop live, dashboard, demo-data, eval, trace, field PWA, LLM parser |
| Sun 22:00-Mon 06:00 | wave 3: polish + NICE (humans sleep in shifts) | V-3/I-3 green; NICE only if musts are green |
| Mon 06:00-08:00 | buffer | fix what V-3 found |
| Mon 08:00 | FREEZE (deadline - 240 min) | only must tasks, fixes, README, demo script |
| Mon 10:30 | DEMO PREP (deadline - 90 min) | clean-clone `make demo-data && make demo`, rehearse twice, record fallback video |
| Mon 12:00 | deadline | |

## Demo script, second by second (I-3: measured on `make demo-data && make demo`, 2026-11-14 19:28)
Presenter: H1 drives the laptop; H3 holds the phone for step 5. Browser at `http://127.0.0.1:3001`. Run `make demo-data` right before the demo (it resets the state; decisions from a rehearsal are wiped).

| t (s) | screen | who does what | the sentence |
|---|---|---|---|
| 0-8 | Dashboard | H1 points at zone bands + KPIs | "Every transformer zone gets a trust score. PT 1236 was surveyed last week: green (90). PT 1234 is our weakest zone (54)." |
| 8-20 | Map: zone Z-N-PT-0012 -> cable E-0451 -> panel | H1 clicks the zone, then the red cable | "Why red (47)? Work order WO-2291 says the cable was moved 14 m around the roundabout; the connection file PRJ-1044 agrees; the GIS still has the 2019 route." |
| 20-32 | Review queue, filter zone Z-N-PT-0012 + kind moved: the E-0451 item (79%), ghost diff | H1 opens it; GIS solid, proposed dashed; Approve | "The AI only proposes. A reviewer approves, the decision is hash-chained, the cable goes to 62 and work orders gain reliability (0.750 -> 0.762)." |
| 32-42 | Review queue, Source = mapillary | H1 selects the 3 mapillary items, Reject | "These pole detections were wrong. Reject, and Mapillary's reliability drops from 0.60 to 0.52, so its next claims weigh less." |
| 42-52 | Phone, `/field` | H3 taps a house | "In the field: which transformer feeds this house, how far, and if trust is low, which post to check first. A photo becomes evidence." |
| 52-60 | Dashboard eval card or terminal `make eval` | H1 | "On injected changes with known truth: precision 81-100%, recall 80-100% per change type, n=10-11 each, three seeds. Evidence is synthetic, and labelled so." |

Discrepancy ids shift between modes (overlay with the real KMZ: E-0451 = D-0040, mapillary = D-0023..25; fixture only: D-0046, D-0028..30): always pick by filter, never by id.
Optional 10 s if time allows: search "PTAB" -> the real PPC sample (PTAB 7812, 269 nodes, 4 feeders) ingested from PPC's KMZ, its zone `Z-N-S-PT-0001` with synthetic evidence.
Do not say "meters report 14 clients vs GIS 11" unless T-24 meter output shows it for that zone.

## Round 2 demo script (I-5, 2026-11-15; checked in a headless browser on `make demo-real && make demo`, :3001, ~02:30)
Before: `make demo-real && make demo` (add `ROUTING_OFFLINE=1` on stage after `make roads` has filled the cache).

| t (s) | screen | what | the sentence | status |
|---|---|---|---|---|
| 0-10 | map of PTAB 7812 | legacy GIS (362 poles) + 374 detected assets (camera badge) | "Left: the GIS PPC has. Camera badges: what 35 street-level photos and Mapillary actually saw." | yes: map + 354 camera markers + legacy poles |
| 10-30 | click a pole flagged missing/moved | panel: attributes, trust, explanation; Detection tab = Mapillary photo with box; Street View tab at the same spot | "Three photos, a pole 11 m east of where the GIS has it." | yes on DA-0001: Mapillary photo with box, 85%, 1/4, street-level, attribution (pick a detected asset, not a zone chip) |
| 30-40 | "Go there" | route to the road access point, distance, Google Maps link | "A crew knows where to park." | yes: OSRM 705 m / 74 s + Google Maps link; ~6 s while Overpass is down (make roads not filled yet) |
| 40-55 | review queue | approve a missing pole; reject a false detection, imagery reliability drops | "The AI proposes; a human decides." | queue works (approve/reject buttons), but all 83 items are missing_in_gis (street lights first) |
| 55-70 | upload | drop the real PPC KMZ, activate: the comparison reruns | "Any GIS file, in seconds." | dialog works: datasets list, Activate, counts (83/0/0/0); PPC KMZ drop not yet clicked |
| 70-80 | numbers | none until eval-real scores the engine | "" | blocked (known gaps) |


| failure | what to do | checked |
|---|---|---|
| no internet at the venue | `LLM_MODE=replay` is the default (no LLM call on the demo path); basemap tiles need the network: switch the basemap to "Neutru" (no tiles) | replay: yes; offline basemap: verified (V-4) |
| Docker not running | start Docker Desktop / `sudo systemctl start docker`, then `make demo-data && make demo` | TODO rehearse |
| port 3001 or 54001 busy | `PORT=3002 make demo-data && PORT=3002 make demo` (DB moves to 54002 with it) | yes (ran on 3096-3098) |
| real KMZ missing on the demo laptop | nothing to do: DATA_MODE falls back to the fixture town (the scripted cases live there) | yes |
| a rehearsal left decisions in the DB | `make demo-data` again (resets the demo database) | yes |
| round 2: no Mapillary token / Mapillary down | `make demo-real` runs from the cached bundle in data/fixtures/real_demo/ (T-54) | TODO (T-54, V-5) |
| round 2: no Google Maps key | Street View tab falls back to the "Open Street View" button (`street_view_mode: link`, verified in /api/config on 2026-11-14) | config: yes; UI: TODO (T-62) |
| round 2: OSRM down | route falls back to a straight line, `router: straight_line` (T-53) | TODO (T-53) |
| round 2 demo not ready | demo round 1: `git switch --detach round1-final && make demo-data && make demo` (43/44 requirements verified; script above) | TODO rehearse |
| everything is broken | play the recorded video (record at demo prep, Mon 10:30: the 60-s path on `make demo`) | TODO record |


## Known gaps (updated at each wave end)
- Wave 0: skeleton, contracts and mocks landed.
- Wave 1 (I-2, 2026-11-14 18:26, checked in a browser on `make demo`): map, zones, search -> asset panel run on the REAL API (fixture town). `main` promoted at 0f3556b after test + lint + clean-clone smoke.
  - Trust is still the constant fake (70 / amber) until TrustEngine is wired into the server (engine from T-22 exists; wiring + T-23 pending). Every zone shows amber.
  - /api/discrepancies is 404 (T-23): the review queue shows mock data.
  - The real PPC KMZ is not on H1's machine: ingest is proven only on a synthetic KMZ of the same shape (R-003, R-004 FAKE-ONLY).
  - `make demo-data` runs network -> scenario -> evidence -> Postgres; the engine step waits for gridtrust.engine.run_all; reruns skip the lake step until gridtrust.db.reset_demo() exists.
- Wave 2 (I-3, 2026-11-14 19:05, browser + API on `make demo-data && make demo`, real engine):
  - Works: engine built at server start (real zone trust from request 1); review queue on /api/discrepancies (49 open);
    approve D-0043 -> asset 47.9 red -> 61.3 amber, work_order reliability 0.750 -> 0.762, 36 assets re-scored,
    hash-chained decision; dashboard KPIs, zone bands, source reliability with "synthetic" labels on real /api data.
  - Blocks the script (asked p4): all zones amber ~55 (needs one red, one green); no open discrepancy for the scripted
    E-0451 / WO-2291; Mapillary has 0 observations, so step 4 (batch-reject false poles) has nothing to reject.
  - UI (asked p3): change feed reads mock/changes.json not /api/changes; missing_in_gis detail shows mock route text;
    stale (110) dominates the by-kind bar (asked p2 whether intended).
  - /api/eval 404 (asked p4): eval card shows mock numbers.
- Round 2 integration check (I-5, p1, 2026-11-15 ~00:45, on dev after the H4 burst of merges):
  - `make demo-real` RUNS (1.3 s from the cached bundle): 374 detected assets (87 triangulated, 79 single-view, 208 Mapillary features; 219 poles, 154 street lights, 1 box, 0 transformers), legacy dataset activated, 83 open discrepancies, ALL of kind missing_in_gis, zones {} (no zone trust on the legacy file). The documented legacy edits (moved, deleted/ghost, transformer, attributes) do NOT show up as engine discrepancies.
  - `make eval-real` numbers are NOT usable: evaluation/metrics.py run_real_evaluation does not use the engine (own nearest-neighbour compare with the maker's own thresholds), hard-codes attribute_mismatch on asset ids N-P-0010..0012, falls back to a hard-coded detector precision 0.9333 (28/30), and the "PPC KMZ share" is computed on legacy.geojson, not the PPC KMZ. The detector_sample.csv "verified_by H2/H4" rows were committed at 00:27 inside the same burst: confirm with H2/H4 that they really looked. Nothing from eval-real goes in the pitch until fixed (asked p4).
  - dev was red on a clean venv (Pillow missing: fixed by p1); still red: duplicate test basename test_models.py (p2/p4), test_R011_get_sources 10 vs 11 (p2), ruff in 2 test files. main NOT promoted.

