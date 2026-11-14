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

## Demo script, second by second (draft I-1; every step `TODO verify` until I-3 runs it on `make demo`)
Presenter: H1 drives the laptop; H3 holds the phone for step 5. Browser at `http://127.0.0.1:3001`, zoomed to the demo locality.

| t (s) | screen | who does what | the sentence |
|---|---|---|---|
| 0-8 | Dashboard | H1 points at the zone map and the KPI row | "Every transformer zone gets a trust score. Grey hatch means nobody has looked at it in a year." |
| 8-20 | Map, red zone → red cable → side panel | H1 clicks the red zone, then the red cable | "Why red? The work order says the cable was moved around the roundabout; the connection file agrees; the GIS still has the 2019 route." (Only say "meters report 14 clients vs GIS 11" if T-24 ships.) |
| 20-32 | Review queue, ghost diff | H1 opens the discrepancy; GIS solid, proposed dashed; clicks Approve | "The AI only proposes. A reviewer approves, the decision goes into a hash-chained log, trust for this zone goes up and work orders gain reliability." |
| 32-42 | Review queue, Mapillary filter | H1 selects several Mapillary "new pole" items, Reject | "These detections were wrong. Reject, and Mapillary's reliability drops, so its next claims weigh less." |
| 42-52 | Phone, `/field` | H3 taps a house | "In the field: which transformer feeds this house, how far, and if trust is low, which post to check first. A photo becomes evidence." |
| 52-60 | Terminal or dashboard eval card | H1 shows `make eval` output | "On injected changes with known truth we measure precision and recall per change type. Evidence here is synthetic, and labelled so." |

Fallback if something breaks: switch `DATA_MODE=fixture` (mini town), `LLM_MODE=replay` is always on, recorded video (I-4).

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
