---
name: skill-forge
description: "Use when a recurring task has no skill or the human asks for one. Creates a small project skill."
---
1. Need: the task happened twice, or a task just succeeded after corrections (process-first: distill the corrections and the final steps into the skill), or the human asked. A one-line rule in AGENTS.md may be enough.
2. Encode what the model does not know: this project's decisions, conventions, procedures, gotchas, output formats. Do not explain generic knowledge ("React is a UI library").
3. Create .agents/skills/<name>/SKILL.md. Frontmatter allows only name, description, license, compatibility, metadata, allowed-tools. Name: lowercase, hyphens, max 64, equals the folder.
4. Description in double quotes: what it does and when, starting "Use when ...", with the words a human would say. Be a little pushy: agents under-trigger skills. Under 300 characters.
5. Body under 60 lines, imperative steps, the reason behind important rules (not shouted MUSTs), success criteria, output format. Deterministic work goes in scripts/. End with the feedback footer from .kit/footer.txt.
6. Test: write 2-3 realistic prompts in docs/skill-tests.md, run them once with the skill and once without (fresh sessions or subagents), keep the skill only if it is clearly better.
7. Third-party skill: run skill-audit first. Then python3 tools/check.py and log the new skill in docs/DECISIONS.md.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
