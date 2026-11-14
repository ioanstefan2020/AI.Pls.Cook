# Risks
| risk | trigger | mitigation |
|------|---------|------------|
| Docker/Postgres missing on a machine or image not pulled | `make db` fails; offline venue | everyone pulls postgis/postgis:16-3.4 today; V-4 offline rehearsal; fallback video |
| Agents still shipping to main after the dev switch | commits appear on origin/main | p2 merges origin/main into dev until all have switched; docs/TEAM-UPDATE.md section 1 |
| Demo quotes meter counts from T-24 (SHOULD, late in cut order) | T-24 cut | drop that sentence from the script (p1) |
| Map mostly grey (no evidence within 365 d) | generators cover few assets | p4 covers most assets of at least 3 zones |
| UI tasks announced done without a running app | T-03 shipped before package.json existed | p5 verifies against the running app; unverified until then |
