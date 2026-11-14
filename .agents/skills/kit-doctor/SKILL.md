---
name: kit-doctor
description: "Use when the kit seems broken, a skill or agent is missing, or on the first run in a new tool. Runs checks and the canary."
---
1. Run python3 tools/check.py and fix every FAIL.
2. Canary: list the MODE line from AGENTS.md, the skills you can see and the agents you can see. Compare with the files on disk.
3. Antigravity tool names differ between agy builds and sign-in routes (Google account: view_file, list_dir, grep_search, replace_file_content, write_to_file, run_command; the API-key route is reported to use read_file, write_file, edit_file). List your exact tool names and compare them with .kit/tools-map.json. If they differ, set agy_profile to google or apikey, or edit the names, then run python3 tools/gen.py. Never guess: a wrong name in a subagent's tools list can hang it.
4. OpenCode: run python3 tools/gen.py --layout. OpenCode 1.x wants mcp.<name> with enabled, 2.x wants mcp.servers.<name> with disabled; a wrong layout can stop OpenCode from starting. If OpenCode was installed or upgraded after this project was created, run python3 tools/gen.py. Then check MCP status (/mcp in agy, opencode mcp list) and disable servers that fail.
5. Claude Code: CLAUDE.md must start with @AGENTS.md; `/agents` lists the kit subagents, skills appear as slash commands; `python3 tools/team.py preflight --tool claude` says whether the folder is trusted (project permissions and hooks are ignored until it is). Test the Stop hook: `echo '{"last_assistant_message":"x"}' | python3 tools/claude_hook.py stop` (silent when the loop is off).
6. Zed: make sure none of .rules, .cursorrules, .github/copilot-instructions.md, AGENT.md exist (Zed would load them instead of AGENTS.md).
7. Gate tools: run python3 tools/ledger.py summary and python3 tools/gate.py loc. If kit.json commands, smoke or targets are empty, say which gate checks are therefore untested.
8. Report what was fixed and what is still UNVERIFIED.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
