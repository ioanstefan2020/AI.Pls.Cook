---
name: skill-evolve
description: "Use at handoff or a hackathon wave end when docs/skill-feedback.md has entries. Turns feedback into small skill and agent edits."
---
1. Read docs/skill-feedback.md. Group by skill or agent. Ignore one-off issues; act on repeats or on clear errors.
2. For each, write the smallest edit: a clarified step, a missing check, a removed rule. Max 3 edits per run. Never remove safety rules (hardware claims, no invented facts, secrets, destructive commands).
3. kit.json evolve = "propose": show the diffs and wait for approval. evolve = "auto": apply to project files, commit "chore: evolve skills", and report the list.
4. Agent edits go to .kit/agents-src, skill edits to .agents/skills; then python3 tools/gen.py (it refreshes the agy, OpenCode and Claude Code copies). Hackathon: only the integration owner evolves, at a wave end, so two agents never edit one skill at once.
5. Run python3 tools/check.py. Move handled entries to the end of docs/skill-feedback.md under "## Applied".
Never edit skills or agents in the middle of a task (it breaks prompt caching and can drift).

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
