---
name: agent-forge
description: "Use when a new specialist agent needs its own permissions or isolated context. Creates it and regenerates agent files."
---
1. Justify: if a skill can do the job, make a skill (cheaper). An agent is for distinct permissions, isolated context or parallel work.
2. Create .kit/agents-src/<name>.md with frontmatter: name, description, kind (primary or subagent), tier (flash, pro or inherit), perms (subset of read, search, edit, run, runsafe, web, task), skills (max 2). Minimal permissions.
3. Body: role, inputs, constraints, report format (max 25 lines).
4. Run python3 tools/gen.py then python3 tools/check.py. Never edit .agents/agents or .opencode/agents directly.
5. Tell the human to restart the tool session so the new agent is discovered.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
