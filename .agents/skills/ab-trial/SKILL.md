---
name: ab-trial
description: "Use to run two approaches to the riskiest task in parallel (two agents), compare with a pre-agreed check and keep the winner."
---
Two agents try different approaches to ONE risk (a sponsor API, a hardware link, a model choice, an algorithm) and the data picks the winner. It doubles the cost of that task only. Use it only when: the task is on the demo path, there is no clear best approach after research, and two agents are free early (wave 0 or 1).
Planning (team-plan does this; or run it later through change-request):
1. Write `docs/trials/<id>.md` BEFORE any code: the question, approach A and B in two lines each, and the measurable pass check (a command): works against the real API, latency under N s, correct on the sample set, lines of code. Plus the deadline for the pick (a clock time, not later than 25 percent of the time to the freeze).
2. Both approaches implement the SAME interface from docs/CONTRACTS.md, each in its own folder owned by its agent (`src/<mod>/a/**`, `src/<mod>/b/**`), selected by an env var or config key (`IMPL=a|b`). Everyone else builds against the contract and the mock, not against either.
3. Tasks: `<id>-a` (owner pA), `<id>-b` (owner pB), `<id>-pick` (owner = the integrator, or p1; deps both; skill ab-trial; size XS), and `<id>-clean` (owner = the loser's agent, created at the pick). Dependents of the risk depend on `<id>-pick`.
Pick (the owner of `<id>-pick`):
4. Run the pre-agreed check on both, on main, with the real thing; record numbers in docs/trials/<id>.md. Pass-fail first, then the stated tie-break. Do not change the criteria after seeing results. Both fail: `team.py ask` (the human decides: another approach, mock, or cut the feature).
5. `python3 tools/note.py decision "<id> trial" "A or B because <numbers>" --source agent`; set the default (`IMPL`) to the winner; `team.py prio <loser-task> cut --why "lost trial"`; add the cleanup task for the loser's agent (delete its folder, keep notes in docs/trials/), `team.py say --to all`.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
