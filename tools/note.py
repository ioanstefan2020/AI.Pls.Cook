#!/usr/bin/env python3
"""note.py - append one line to a project note in one tiny call. Use it instead of edit_file for logs and tables.

Why: in a real tailoring run (v1.4, 87 model calls) 19 edit calls on docs/DISCOVERY.md and docs/DECISIONS.md added about 28k tokens of
context before the plan was even written, and every later call re-read them. Appending a row costs about 100 tokens here.

  python3 tools/note.py decision "Which test runner?" "pytest" --source human
  python3 tools/note.py decision --many  <<'EOF2'          one row per line:  question | answer | source
  python3 tools/note.py discovery "question" "why asked" "answer" [--research yes|no] [--affects D-03]
  python3 tools/note.py assume "what is assumed" "why" "risk if wrong"
  python3 tools/note.py kitchange "what changed in the kit and why"
  python3 tools/note.py log "one line" | memory "rule and reason" | feedback "skill | problem | fix idea"
  python3 tools/note.py lock                                   the human replied LOCK: marks the decisions as frozen (tailoring can resume after it)
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path.cwd()
DOCS = ROOT / "docs"


def lines_of(p, header):
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(header)
    return p.read_text().split("\n")


def insert_row(p, header, row, after_heading=None):
    ls = lines_of(p, header)
    start = 0
    if after_heading:
        for i, l in enumerate(ls):
            if l.strip().lower().startswith(after_heading.lower()):
                start = i
                break
        else:
            ls += ["", after_heading, "| id | |", "|--|--|"]
            start = len(ls) - 3
    i = start
    while i < len(ls) and not ls[i].startswith("|"):
        i += 1
    if i >= len(ls):
        ls.append(row)
    else:
        while i < len(ls) and ls[i].startswith("|"):
            i += 1
        ls.insert(i, row)
    p.write_text("\n".join(ls))


def next_id(p, prefix):
    n = 0
    if p.exists():
        for m in re.finditer(r"^\|\s*" + prefix + r"-(\d+)\s*\|", p.read_text(), re.M):
            n = max(n, int(m.group(1)))
    return f"{prefix}-{n + 1:02d}"


def clean(x):
    return str(x).replace("|", "/").replace("\n", " ").strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["decision", "discovery", "assume", "kitchange", "log", "memory", "feedback", "lock"])
    ap.add_argument("text", nargs="*")
    ap.add_argument("--source", default="human")
    ap.add_argument("--research", default="no")
    ap.add_argument("--affects", default="")
    ap.add_argument("--many", action="store_true", help="read one row per line from stdin")
    a = ap.parse_args()
    today = date.today().isoformat()
    D, DI = DOCS / "DECISIONS.md", DOCS / "DISCOVERY.md"
    batches = [l for l in sys.stdin.read().splitlines() if l.strip()] if a.many else None
    args = [[x.strip() for x in l.split("|")] for l in batches] if batches else [a.text]
    n = 0
    for t in args:
        if a.kind == "decision":
            if len(t) < 2:
                sys.exit('need: "question" "answer" [--source ...]')
            src = t[2] if len(t) > 2 and a.many else a.source
            insert_row(D, "# Decisions\n| id | question | answer | date | source |\n|----|----------|--------|------|--------|\n",
                       f"| {next_id(D, 'D')} | {clean(t[0])} | {clean(t[1])} | {today} | {clean(src)} |")
        elif a.kind == "discovery":
            if len(t) < 3:
                sys.exit('need: "question" "why asked" "answer"')
            insert_row(DI, "# Discovery log\n| id | question | why asked | answer | research-driven | affects |\n|----|----------|-----------|--------|-----------------|---------|\n",
                       f"| {next_id(DI, 'Q')} | {clean(t[0])} | {clean(t[1])} | {clean(t[2])} | {a.research} | {clean(a.affects)} |")
        elif a.kind == "assume":
            if len(t) < 2:
                sys.exit('need: "assumption" "why" ["risk if wrong"]')
            insert_row(DI, "# Discovery log\n", f"| {next_id(DI, 'A')} | {clean(t[0])} | {clean(t[1])} | {clean(t[2]) if len(t) > 2 else ''} |",
                       after_heading="## Assumptions")
        elif a.kind == "kitchange":
            lines_of(D, "# Decisions\n")
            with D.open("a") as f:
                f.write(f"\n- {today} kit change: {clean(' '.join(t))}")
        elif a.kind in ("log", "memory", "feedback"):
            p = DOCS / {"log": "LOG.md", "memory": "MEMORY.md", "feedback": "skill-feedback.md"}[a.kind]
            lines_of(p, f"# {a.kind}\n")
            with p.open("a") as f:
                f.write(f"\n- {clean(' '.join(t))}")
        elif a.kind == "lock":
            insert_row(D, "# Decisions\n| id | question | answer | date | source |\n|----|----------|--------|------|--------|\n",
                       f"| LOCK | decisions frozen | LOCK | {today} | human |")
        n += 1
    print(f"{n} {a.kind} note(s) written")


if __name__ == "__main__":
    main()
