---
name: git-flow
description: "Use when committing, branching, opening pull requests or running parallel worktrees. Small commits, safe merges."
---
- One commit per task: "type(scope): summary" (feat, fix, test, docs, refactor, chore). One concern per commit. Never commit secrets or .env.
- Bug fixes are separate `fix:` commits so rework stays visible. Merge milestone branches with --no-ff; never squash them into one commit.
- Branch per task or milestone (task/<id>-slug). Keep main green.
- Parallel agents: git worktree add ../<project>-<id> -b task/<id>; merge back one at a time and run the tests after each merge.
- Pull request (gh pr create if gh is installed): description written from the real diff: what changed, why, how it was tested (evidence class), risks, what to check by hand.
- Never force-push main. Never rewrite shared history. Ask before any destructive git command.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
