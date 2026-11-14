---
name: team-build
description: "Use on team-build, or to build your part as p1-pN: runs without stopping until everything is done or a real question comes up."
---
Everything goes through `python3 tools/team.py` (git underneath). No force-push. No edits outside your paths: ship refuses them.
WHEN YOU MAY END YOUR TURN depends on the MODE (`team.py mode`, also printed by `team.py next`):
- interactive (default): only (1) `team.py finished` exits 0 and the final report is written; (2) a `QUESTION:` with nothing else ready; (3) `STUCK:` (the same failure survived 3 different attempts; say what you tried).
- continuous: only (1), (3), or nothing workable left at all (after `team.py wait`). Never ask in chat: questions are queued with `team.py ask --task T-xx`.
A finished task, wave, gate, summary or "shall I continue?" is NEVER a reason: go straight on. In Claude Code the Stop hook enforces this while the loop is on. State is in files and git, not in your memory: after a compaction re-read AGENTS.md, docs/PLAN-SPLIT.md, docs/CONTRACTS.md, then `team.py inbox` and `team.py next`.
Setup, once per clone:
1. `team.py me`. If it fails ask ONE question: "Which agent are you: p1..pN?" (show each one's role, human, tool and folders), then `team.py me pK`. Never guess. Two agents of one human run in two clones (`team.py clone-as pK`), never in one folder.
2. `team.py preflight`. FAIL on git identity, remote or push access: tell the human the exact fix and wait (nothing can ship). Permissions: agy `python3 tools/agy_allow.py --apply` then restart agy; Claude Code: the folder must be trusted once (start `claude` interactively, accept) so .claude/settings.json applies; OpenCode: permissions are in the agent files. Tell the human once, then carry on.
3. `team.py hook install`, `team.py loop on`. Read AGENTS.md, docs/PLAN-SPLIT.md, docs/CONTRACTS.md, then `team.py pull`, `inbox`, `board`. Dev servers and tests use `PORT=$(python3 tools/team.py port)`, never the default port.
Loop:
a. `team.py next` (prints CLOCK and MODE). Exit 0: take the first task, must before should before nice; if it says `load skill X`, load that skill first. Exit 2 (blocked): build mocks, tests or docs inside your paths; when nothing is left `team.py wait --timeout 300`; after 3 timeouts in a row `team.py say --type blocked` naming who is silent, and keep waiting (continuous) or ask (interactive). Exit 3: your tasks are done: if not finished, cross-review or test what others pushed, report with `say`, then `wait`. Exit 4: demo phase, see freeze-and-ship. Exit 5: only tasks parked on your questions remain: follow what it prints.
b. `team.py start T-xx`. Read its "read first" files and the contract before coding. Build on the others' work; do not rewrite it.
c. Implement with skill tdd. XS and S yourself; M and L: up to max_parallel engineer subagents on disjoint files (skill delegate), then qa-tester. In a tool without named subagents do their work yourself with the same checks. Need a change in someone else's files: `team.py say --to pK --type question "..."` and continue with a mock. A contract change: edit docs/CONTRACTS.md, `team.py say --to all --type info "..."`.
d. Green slice: `ledger.py verify` the task's requirements (class REAL only with a real check), commit. The hook ships it. Ship exit 5 (conflict) or 4 (not your file): fix as it says or ask the owner with `say`. Exit 6 (network): carry on, ship again at the next commit and before done.
e. `team.py done T-xx` (refused until pushed; announces what it unlocks).
f. `team.py inbox` after every task; answer teammates with `say`; an `answer` from a human is a decision: `note.py decision`, then act on it.
g. Wave end, a new phase, or behind schedule: skill scope-cut. Wave end for the integration owner: skill final-gate (fix the gaps yourself), then skill-evolve on docs/skill-feedback.md (max 3 small edits, `gen.py`, commit).
A denied tool call is not a reason to loop: try another safe way once; else ask with the exact permission rule needed.
QUESTIONS for the humans: `team.py ask "question" --task T-xx --options "a|b|c" --rec a` (recorded, on the board, alerts). Only when: no safe reversible default; a contract others rely on must change and its owner did not answer; a credential, account or hardware is needed; something destructive; a must-task would be cut. interactive: finish every other ready task, `say` you are blocked, then end your message with the printed `QUESTION:` line. continuous: it prints QUEUED; do not stop, go on with other work. When the answer comes (chat or inbox): `note.py decision`, continue at once.
Switching: the human says "continuous" -> `team.py mode continuous`; "interactive" -> `team.py mode interactive`, then ask every queued question it prints in ONE message; "pause" -> `team.py loop off`, finish the step cleanly, report.
Everything else: take the safe default and log `python3 tools/note.py assume "what" "why" "risk"`; list the assumptions in your final report.
Finish: when `team.py finished` exits 0, p1 runs final-gate then freeze-and-ship, the integrator or demo owner writes the demo script and README, the others `say` they are free. Final message: what is done, known gaps, assumptions, queued questions, how to run it.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
