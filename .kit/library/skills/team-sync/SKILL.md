---
name: team-sync
description: "Use for the slower branch-and-PR way of teamwork (claims, pull requests, one integration owner). Hackathons use team-build."
---
Branch and PR mode (team.json mode "branch"). For a hackathon or any fast team work use team-plan and team-build (trunk mode: everybody on main, every commit shipped, agents talk through docs/comms). Teamwork runs over git with tools/team.py (python3 tools/team.py --help). Never force-push, never merge to main unless you are the integration owner.
1. Once per machine: python3 tools/team.py me <your name>. Setup, done once by one person: team.py init --integration <name> --member name:'paths' ... then write docs/CONTRACTS.md, commit and push both.
2. Before a task: team.py status (claims, free backlog tasks, overlaps). Take it with team.py claim <id> [--worktree]; a taken task is refused, pick another. One task per claim.
3. Work only inside your paths: team.py check-owned. A file you do not own: ask the human to ask its owner; interface changes go in docs/CONTRACTS.md first.
4. After each green slice: commit small, team.py sync (rebases on origin/main and previews conflicts; on a conflict stop and tell the human), then team.py push [--pr] (runs lint and test from kit.json first).
5. The integration owner lands with team.py land <id>: merge --no-ff, tests, push, claim released. A failing test undoes the merge.
6. After every push run team.py status. If it reports an overlap with another branch, stop and tell the human before going further.
7. Checkpoint every 30-45 minutes: everyone syncs, runs the tests, says blockers in one line. Shared append-only notes (LOG, DECISIONS) merge by themselves; do not hand-edit other people's BACKLOG rows. Requirement ids are R-<name>-NNN.
8. Print each person's start prompt with team.py start-prompt <name>.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
