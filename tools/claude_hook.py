#!/usr/bin/env python3
"""claude_hook.py - Claude Code hooks for the kit (wired by tools/gen.py into .claude/settings.json).

  session-start   prints the kit state into the session context: profile, who am I, mode, loop, clock,
                  and after a compaction the files to re-read (Claude Code adds SessionStart stdout to the context)
  stop            while the build loop is on (python3 tools/team.py loop on, done by skill team-build) it refuses
                  an ending that the rules do not allow and tells the agent what to do instead. The decision is
                  python3 tools/team.py can-stop, the same for every tool.

Safe by design: any error, a missing team plan or the loop being off lets the agent stop. Never blocks a human.
Test by hand:  echo '{"last_assistant_message":"done"}' | python3 tools/claude_hook.py stop
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parent.parent)
TEAM = [sys.executable, str(ROOT / "tools" / "team.py")]


def read_input():
    try:
        return json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return {}


def last_message(d):
    if d.get("last_assistant_message"):
        return d["last_assistant_message"]
    tp = d.get("transcript_path")
    if not tp or not Path(tp).exists():
        return ""
    try:
        lines = Path(tp).read_text(errors="replace").splitlines()[-200:]
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        msg = e.get("message") or {}
        if e.get("type") == "assistant" or msg.get("role") == "assistant":
            c = msg.get("content")
            if isinstance(c, str):
                return c
            texts = [b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text"]
            if texts:
                return "\n".join(texts)
    return ""


def run(args, stdin=""):
    env = dict(os.environ, KIT_ROOT=str(ROOT))
    return subprocess.run(TEAM + args, input=stdin, capture_output=True, text=True, cwd=ROOT, env=env, timeout=80)


def stop(d):
    if not (ROOT / "tools" / "team.py").exists() or not (ROOT / ".kit" / "loop").exists():
        return 0
    r = run(["can-stop", "--json"], last_message(d))
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return 0
    if res.get("allow"):
        return 0
    print(json.dumps({"decision": "block", "reason": "[kit build loop] " + res.get("reason", "keep working: python3 tools/team.py next")}))
    return 0


def session_start(d):
    L = []
    try:
        kj = json.loads((ROOT / "kit.json").read_text())
        L.append(f"[kit] agent-kit {kj.get('version', '?')}, profile {kj.get('profile', '?')}. Rules: AGENTS.md (imported by CLAUDE.md).")
    except (OSError, ValueError):
        return 0
    if (ROOT / ".kit" / "team.json").exists():
        r = run(["mode", "--json"])
        try:
            m = json.loads(r.stdout.strip().splitlines()[-1])
            who = m.get("me") or "not set (skill team-build asks: team.py me pK)"
            L.append(f"[kit] you are {who}; mode {m['mode']} ({m['source']}); build loop {'ON' if m['loop'] else 'off'}.")
        except (ValueError, IndexError, KeyError):
            pass
        c = run(["clock"])
        line = (c.stdout.strip().splitlines() or [""])[0]
        if line.startswith("CLOCK"):
            L.append("[kit] " + line)
    if d.get("source") == "compact":
        L.append("[kit] The context was just compacted: re-read AGENTS.md, docs/PLAN-SPLIT.md and docs/CONTRACTS.md, then run "
                 "python3 tools/team.py inbox and python3 tools/team.py next before you continue. State is in files and git, not in the summary.")
    elif (ROOT / ".kit" / "loop").exists():
        L.append("[kit] The build loop is on: continue skill team-build (python3 tools/team.py inbox, then next).")
    print("\n".join(L))
    return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    d = read_input()
    try:
        if cmd == "stop":
            return stop(d)
        if cmd == "session-start":
            return session_start(d)
    except Exception as e:  # never trap the agent because of a hook bug
        print(f"kit hook error (ignored): {e}", file=sys.stderr)
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
