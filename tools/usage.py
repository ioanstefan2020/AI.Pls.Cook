#!/usr/bin/env python3
"""usage.py - measured token use of this project, read from the Antigravity (agy) transcripts.

Why: in the v1.4 trial tokens were an estimate (characters / 4). agy transcripts carry real counters on every
model step: input_tokens (not served from cache), cache_read_tokens (served from cache) and output_tokens.
The size of the context on one call is input_tokens + cache_read_tokens. Long sessions cost most through
cache reads (every call re-reads the whole context), not through fresh input.

  python3 tools/usage.py                      all sessions of this project (matched by the project path)
  python3 tools/usage.py --since 2026-11-08T10:00:00Z
  python3 tools/usage.py --current            the newest main session only: calls, context now, advice
  python3 tools/usage.py --current --check    exit 1 when the context is above kit.json session.max_context_tokens
  python3 tools/usage.py --nudge              one line, only when the context is at 80% of the limit or more (the commands run after each task print it)
  python3 tools/usage.py --json               machine readable (used by tools/gate.py)
  python3 tools/usage.py --files 'bundle/transcripts/*.jsonl' --match /home/me/proj    offline analysis of copies

Finds ~/.gemini/antigravity-cli/brain/<session>/.system_generated/logs/transcript.jsonl (verified on agy, Nov 2026).
Sessions that start with a system message are sub-agents; sessions that start with a user request are main.
OpenCode keeps its sessions elsewhere and is not read here: use its own /stats. Tokens are never invented:
nothing found means "not measured".
"""
import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path.cwd()
DEFAULT_GLOBS = ["~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl",
                 "~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl"]
DEFAULT_LIMIT = 60000
MODEL = re.compile(r"Model Selection` from .*? to (.+?)\.\s", re.S)


def kit_cfg():
    p = ROOT / "kit.json"
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        return {}


def read_rows(path):
    rows = []
    try:
        with open(path, errors="replace") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        pass
    except OSError:
        pass
    return rows


def session_of(path, rows, since=""):
    """One session. With `since`, only the model calls made at or after that time are counted (a session that started before
    the previous gate but is still running must be counted from the gate on: the first version dropped it entirely)."""
    pr = [r for r in rows if r.get("type") == "PLANNER_RESPONSE" and (not since or (r.get("created_at") or "") >= since)]
    if not pr:
        return None
    ins = [int(r.get("input_tokens") or 0) for r in pr]
    cache = [int(r.get("cache_read_tokens") or 0) for r in pr]
    out = [int(r.get("output_tokens") or 0) for r in pr]
    ctx = [i + c for i, c in zip(ins, cache)]
    first = rows[0] if rows else {}
    model = ""
    for r in rows[:6]:
        m = MODEL.search(r.get("content") or "")
        if m:
            model = m.group(1)
            break
    sid = re.search(r"brain[/_]+([0-9a-f-]{8,})", str(path))
    return {
        "id": (sid.group(1) if sid else Path(path).stem)[:8],
        "start": rows[0].get("created_at", ""), "end": rows[-1].get("created_at", ""),
        "kind": "sub" if first.get("type") == "SYSTEM_MESSAGE" else "main",
        "calls": len(pr), "input": sum(ins), "cache_read": sum(cache), "output": sum(out),
        "context_now": ctx[-1], "context_peak": max(ctx), "model": model,
        "path": str(path),
    }


def collect(match=None, since="", files=None):
    """Return sessions (list of dicts) whose transcript mentions `match`, started at or after `since`."""
    paths = []
    for g in (files or DEFAULT_GLOBS):
        paths += glob.glob(os.path.expanduser(g))
    out = []
    for p in sorted(set(paths)):
        try:
            if match and match not in Path(p).read_text(errors="replace"):
                continue
        except OSError:
            continue
        s = session_of(p, read_rows(p), since)
        if s:
            out.append(s)
    out.sort(key=lambda s: s["start"])
    return out


def current(match, recent=4):
    """The running main session of this project, found fast: only the newest transcripts are read."""
    paths = []
    for g in DEFAULT_GLOBS:
        paths += glob.glob(os.path.expanduser(g))
    paths.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    for p in paths[:recent]:
        try:
            if match not in Path(p).read_text(errors="replace"):
                continue
        except OSError:
            continue
        s = session_of(p, read_rows(p))
        if s and s["kind"] == "main":
            return s
    return None


def nudge_line(match, root=None):
    """One line when the running session is at 80 percent of the limit or more, else nothing (costs no tokens when all is well).
    Printed by the commands an agent runs after every task (ledger verify, gate, team next/done), because advice in AGENTS.md alone
    was not followed: a real run reached 101k of context against a 60k limit."""
    try:
        global ROOT
        if root:
            ROOT = Path(root)
        limit = int(kit_cfg().get("session", {}).get("max_context_tokens", DEFAULT_LIMIT))
        if limit <= 0:  # hackathon profile: no kit limit, agy compacts by itself
            return ""
        s = current(match)
        if not s or s["context_now"] < 0.8 * limit:
            return ""
        if s["context_now"] >= limit:
            return (f"HANDOFF NOW: this session's context is {fmt(s['context_now'])}, above the {fmt(limit)} limit ({s['calls']} calls). "
                    "Finish the task in hand, run skill handoff, then start a fresh session. Every further call re-reads all of it.")
        return f"CONTEXT {fmt(s['context_now'])} of {fmt(limit)}: finish this task, then run skill handoff and start a fresh session."
    except Exception:
        return ""


def totals(sessions):
    t = {k: sum(s[k] for s in sessions) for k in ("calls", "input", "cache_read", "output")}
    t["sessions"] = len(sessions)
    t["processed"] = t["input"] + t["cache_read"]
    return t


def fmt(n):
    return f"{n / 1000:.0f}k" if n < 1_000_000 else f"{n / 1_000_000:.2f}M"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--match", default=str(ROOT), help="project path that must appear in the transcript (default: this directory)")
    ap.add_argument("--since", default="", help="ISO time, e.g. 2026-11-08T10:00:00Z")
    ap.add_argument("--files", action="append", help="glob of transcript files (default: the agy folders)")
    ap.add_argument("--current", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--nudge", action="store_true", help="print one line only when the context is at 80 percent of the limit or more")
    a = ap.parse_args()

    if a.nudge:
        line = nudge_line(a.match)
        if line:
            print(line)
        return 0

    if a.current and int(kit_cfg().get("session", {}).get("max_context_tokens", DEFAULT_LIMIT)) <= 0:
        print("no kit limit in this profile (kit.json session.max_context_tokens 0): agy compacts the context itself")
        return 0
    ss = collect(a.match, a.since, a.files)
    if a.json:
        print(json.dumps({"sessions": ss, "totals": totals(ss)}, indent=2))
        return 0
    if not ss:
        print("tokens: not measured (no agy transcript mentions this project; OpenCode: use its /stats)")
        return 0
    if a.current:
        mains = [s for s in ss if s["kind"] == "main"] or ss
        s = max(mains, key=lambda x: x["end"])
        limit = int(kit_cfg().get("session", {}).get("max_context_tokens", DEFAULT_LIMIT))
        print(f"session {s['id']}: {s['calls']} calls, context now {fmt(s['context_now'])} (peak {fmt(s['context_peak'])}), "
              f"cache reads {fmt(s['cache_read'])}, output {fmt(s['output'])}; limit {fmt(limit)}")
        if limit <= 0:
            print("no kit limit in this profile (kit.json session.max_context_tokens 0): agy compacts the context itself")
            return 0
        if s["context_now"] > limit:
            print("HANDOFF: context is above the limit. Finish the task, run skill handoff, start a fresh session. "
                  "Every further call re-reads this whole context.")
            return 1 if a.check else 0
        print("ok: below the limit")
        return 0
    print(f"{'session':9}{'kind':5}{'start':21}{'calls':>6}{'fresh in':>10}{'cache rd':>10}{'out':>8}{'ctx peak':>10}  model")
    for s in ss:
        print(f"{s['id']:9}{s['kind']:5}{s['start']:21}{s['calls']:>6}{fmt(s['input']):>10}{fmt(s['cache_read']):>10}"
              f"{fmt(s['output']):>8}{fmt(s['context_peak']):>10}  {s['model']}")
    t = totals(ss)
    print(f"TOTAL {t['sessions']} sessions, {t['calls']} model calls: fresh input {fmt(t['input'])}, cache reads {fmt(t['cache_read'])}, "
          f"output {fmt(t['output'])} (processed {fmt(t['processed'])})")
    main_ = totals([s for s in ss if s["kind"] == "main"])
    sub = totals([s for s in ss if s["kind"] == "sub"])
    if sub["sessions"]:
        print(f"main sessions {fmt(main_['processed'])} processed, sub-agents {fmt(sub['processed'])} processed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
