---
name: wiring-audit
description: "Use when the system has services, workers, handlers or jobs, and at each gate. Finds code written and tested but never started."
---
1. Run python3 tools/wiring_audit.py. Treat every finding as a bug until proven otherwise.
2. For each finding wire it into the entry point (lifespan, main, router, route table) and add a test that boots the application and checks the component is running (health endpoint, metric, row in storage).
3. Then prove the data path: start the system, wait, read the real store. A table that stays at zero rows means a dead path, whatever the unit tests say.
4. Ignore a finding only with a reason, in kit.json wiring.ignore.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
