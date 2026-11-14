# Discovery log
| id | question | why asked | answer | research-driven | affects |
|----|----------|-----------|--------|-----------------|---------|

## Assumptions (shown to the human at LOCK)
| id | assumption | why | risk if wrong |
|----|------------|-----|---------------|
| A-01 | teammate names are placeholders H2, H3, H4 in team.json | human chose placeholders at kickoff | low: each person runs team.py set pK --human <name> |
| A-02 | smoke ready_url is http://127.0.0.1:3001/api/health (p1 port) | gate.py does not expand ${PORT} in smoke | T-00 must confirm make demo serves on 3001 when PORT unset or PORT=3001 |
| A-03 | skill-forge step 6 (A/B prompt tests of the 6 new skills) skipped at kickoff | time; bodies are spec extracts from MASTER-PLAN and DOMAIN | low: skill-evolve fixes them at wave end from skill-feedback |
| A-04 | Sample folder/field names (serie 5/6/7, Plecare A-D, Tip/Sectiune/Lungime) as reported by p2 | file not yet on H1's machine | mapping may need edits when the real file is profiled here |
| A-05 | D-49 street_view_mode default link (Street View opens in a new tab); embed mode built and switchable in config | 2019 Google terms 3.2.4(e) forbid Google services with a non-Google map in one app; current text unverified | low: H1 can flip to embed in one config line |
| A-06 | roads fetched per 0.01 deg tile around the asset, not the config bbox | active network spans fixture town + PPC sample, config bbox misses the fixture | more Overpass calls (one per tile); prefetch in T-54 |
