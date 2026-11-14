# Discovery log
| id | question | why asked | answer | research-driven | affects |
|----|----------|-----------|--------|-----------------|---------|

## Assumptions (shown to the human at LOCK)
| id | assumption | why | risk if wrong |
|----|------------|-----|---------------|
| A-01 | teammate names are placeholders H2, H3, H4 in team.json | human chose placeholders at kickoff | low: each person runs team.py set pK --human <name> |
| A-02 | smoke ready_url is http://127.0.0.1:3001/api/health (p1 port) | gate.py does not expand ${PORT} in smoke | T-00 must confirm make demo serves on 3001 when PORT unset or PORT=3001 |
| A-03 | skill-forge step 6 (A/B prompt tests of the 6 new skills) skipped at kickoff | time; bodies are spec extracts from MASTER-PLAN and DOMAIN | low: skill-evolve fixes them at wave end from skill-feedback |
