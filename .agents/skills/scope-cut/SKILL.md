---
name: scope-cut
description: "Use when behind schedule, when the clock changes phase, or on scope cut: cut by priority so the demo ships on time."
---
1. `python3 tools/team.py clock` and `team.py board`. Remaining work = tasks not done or cut. Time left to the freeze = clock minus the freeze margin. Sizes (agent plus review): XS 15 min, S 30, M 60, L 120, per person, in parallel.
2. If any person's remaining must-tasks do not fit in 70 percent of the time left, cut: `team.py prio T-xx nice|cut --why "..."`, lowest demo value first: cut nice, then downgrade should to nice. A cut task unblocks its dependents (the contract and the mock stand in). Never cut a task the 60-second demo needs without a QUESTION to the human.
3. Say what changed to everyone: `team.py say --to all --type info "cut T-12, T-15: reason"`.
4. In the freeze phase only must tasks, fixes, the README and the demo script remain. In the demo phase no code except a blocker; run the clean-clone test (`python3 tools/smoke.py`), rehearse the demo, record the fallback video.
5. Log the cut in docs/DECISIONS.md with `python3 tools/note.py decision "scope cut" "..." --source agent`.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
