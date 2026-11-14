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
