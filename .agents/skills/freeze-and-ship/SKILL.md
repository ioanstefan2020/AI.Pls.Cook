---
name: freeze-and-ship
description: "Use in the last hours before a deadline or on ship it. Freeze, clean-clone test, README, run script, honest final report."
---
1. Freeze features: only blockers from now on.
2. Run python3 tools/smoke.py (clean clone, the documented quickstart exactly as written). Fix what breaks.
3. Run skill final-gate. The final report opens with Known gaps and untested claims, then Verified, then Delivered. Never claim "production" for something that was not executed.
4. README: what and why, one-command run, demo steps, screenshots, stack, team, known limits (the gaps from the gate).
5. Demo script with timings and the fallback. Pitch bullets: problem, solution, live demo, tech, what is next.
6. No secrets in the repo or history. License if needed. Tag the release.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
