---
name: deslop
description: "Use before a pull request or finishing an M or L task. Removes AI artifacts that do not match the codebase style."
---
1. git diff <base>...HEAD. For every hunk, compare with the style of the neighbouring code. A new project with no style yet: say so and skip.
2. Remove what an agent adds but the codebase would not: comments that restate the code, verbose docstrings in files that have none, defensive checks on trusted internal paths, needless casts and any-types, debug prints, unused imports and variables, helpers that duplicate existing ones, single-use wrappers, unrelated formatting churn, agent TODOs, chatty prose in comments.
3. Keep: validation at trust boundaries, error handling that prevents data loss, comments that explain why.
4. Re-run the tests, show the diff stat before and after, commit "chore: deslop".

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
