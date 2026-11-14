---
name: night-shift
description: "Use before humans sleep, or on night shift: queue questions, never wait for humans, keep the morning report fresh."
---
For the long hours when the humans sleep in turns. The agents keep building; the humans find a report and a short question list in the morning.
Before sleeping (a human, 5 minutes):
1. `python3 tools/team.py mode continuous --all --until 2026-11-15T07:00+02:00` (same as `team.py night on --until ...`: team-wide continuous mode; commits and pushes the flag; every agent sees it in `team.py next`). Off with `team.py mode interactive --all` (or `night off`). One agent only: drop --all.
2. On each machine: `python3 tools/team.py preflight` OK; agy: `python3 tools/keepalive.py --wait-answer` in its own terminal (restarts an agent that ends its turn); Claude Code: `team.py loop` is on (its Stop hook keeps it going); the laptop not asleep (power settings), charger in.
3. On one machine: `python3 tools/alert.py --ntfy <long-random-topic>` so a real blocker wakes someone.
4. Make sure the must tasks do not wait on a human answer: answer open questions now (`team.py questions`).
Agents during the night:
5. A question: `team.py ask "..." --task T-xx --options "a|b" --rec a` (recorded, on the board), then take the SAFE REVERSIBLE default, `note.py assume "what" "why" "risk"`, and continue. Never end your turn, never wait for an answer to a question that has a safe default. Only a question with NO safe default (a credential, an account, destructive, a must-task to cut) blocks its own task: do everything else, then `team.py wait` in a loop.
6. No big risky changes at night: prefer tests, the verifier's and reviewer's work, docs, mocks, polishing the demo path, and small reversible commits. No contract changes unless the owner answered.
7. Every 2 hours: `python3 tools/team.py morning --write` (progress, open questions, assumptions, silent agents) and commit it with the next change.
In the morning (a human, 10 minutes): `python3 tools/team.py morning`, answer each question with `team.py answer pK "..." --q <id>`, read every assumption, `team.py night off`, look at the board and the clock.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
