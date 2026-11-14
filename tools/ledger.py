#!/usr/bin/env python3
"""ledger.py - the requirements ledger (docs/requirements.json) and its rules.

Why: in trials an agent declared completion at half the requested size, shipped services that were
unit-tested but never started, self-scored 96/100, and later marked 16 of 16 requirements "verified REAL"
with checks like `test -f src/sim/index.ts`, `make -n demo` and a whole-suite `vitest run` shared by
unrelated rows. So verification is not "exit code 0 of any command": the check must RUN, must not be
trivial, and must be TRACED to the requirement (a test file or filter that names the requirement id or one
of its keywords), or be an explicit behaviour probe with a stated reason. The auditor still reads every
check. Edit the ledger only through this tool, never by hand.

  python3 tools/ledger.py add --text "..." --source "user prompt" [--id R-007] [--tasks M1-01,M1-02] [--keywords sse,stream] [--umbrella]
  python3 tools/ledger.py add-many [--file F]     lines:  text | source | T1,T2 | kw1,kw2 | umbrella   (last two optional)
  python3 tools/ledger.py set R-007 --status in-progress|claimed|deviated|dropped [--note ".."] [--approved-by human] [--keywords a,b]
  python3 tools/ledger.py verify R-007 --class REAL|FAKE-ONLY|MOCKED --check "<command>"
        the command runs; exit 0 + not trivial + traced (file/filter mentions R-007 or a keyword) = verified
  python3 tools/ledger.py verify R-007 --class REAL --check "<command>" --probe "why this shows real behaviour"
  python3 tools/ledger.py verify R-007 --class REAL --human "what the human saw"   (human-attested: listed apart, not machine-checked)
  python3 tools/ledger.py verify-all [--map docs/verify-map.json]   run every mapped check: [{"id","check","class","probe"}]
  python3 tools/ledger.py reverify [--id R-007]   re-run every recorded check; a check that now fails demotes the requirement to claimed
  python3 tools/ledger.py audit                   re-judge every verified entry against the evidence rules (exit 1 on weak ones)
  python3 tools/ledger.py list [--status X]   summary   trace   render

Tag tests with the requirement id in their names, e.g. it("R-007 streams events over SSE").
Each verification records the command, exit code, duration, git commit and a hash of the output tail, so a
third party can re-run it. An --umbrella requirement (a whole-suite property such as "all tests pass") may use a whole-suite command.
Statuses: planned, in-progress, claimed (agent says done, NOT verified), verified, deviated, dropped.
Evidence classes: REAL (the real system path), FAKE-ONLY (proven only against a fake), MOCKED (network or
dependency mocked), UNTESTED. Only REAL counts as done; the gate lists the rest as gaps.
"""
import argparse
import hashlib
import json
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd()
LEDGER = ROOT / "docs" / "requirements.json"
VIEW = ROOT / "docs" / "REQUIREMENTS.md"
BACKLOG = ROOT / "docs" / "BACKLOG.md"
STATUSES = ("planned", "in-progress", "claimed", "verified", "deviated", "dropped")
CLASSES = ("REAL", "FAKE-ONLY", "MOCKED", "UNTESTED")


def nudge():
    """Print the context warning (usage.py) when the session is at 80 percent of its limit: nothing when all is well."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import usage
        line = usage.nudge_line(str(ROOT))
        if line:
            print(line)
    except Exception:
        pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load():
    if LEDGER.exists():
        return json.loads(LEDGER.read_text())
    return {"version": 2, "requirements": []}


def save(d):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def find(d, rid):
    for r in d["requirements"]:
        if r["id"] == rid:
            return r
    sys.exit(f"no such requirement: {rid}")


def log(r, status, by, note=""):
    r["history"].append({"ts": now(), "status": status, "by": by, "note": note})


MASKED = re.compile(r"(\|\||;|&&)\s*(true|:|exit\s+0)\s*$|^\s*(true|:|exit\s+0|echo\b|printf\b|sleep\b)|set\s+\+e", re.I)


TRIVIAL = [r"^\s*(true|false|:)\s*$", r"^\s*(echo|printf|ls|cat|head|tail|wc|stat|which|pwd|date|file)\b",
           r"^\s*(test|\[)\s+-[a-zA-Z]\b", r"\bcommand\s+-v\b"]
DRYRUN = [r"\bmake\s+(-\w*n\w*\b|--dry-run|--just-print)", r"--dry-run\b", r"--version\b", r"--help\b"]
SUITE_ONLY = re.compile(r"^\s*(npx\s+)?(vitest|jest|pytest|py\.test|mocha|ava|tap)(\s+run)?(\s+(-q|--run|--silent|-x|-v|--coverage))*\s*$|^\s*(npm|pnpm|yarn)\s+(run\s+)?test\s*$|^\s*make\s+test\s*$|^\s*(cargo|go)\s+test(\s+\./\.\.\.)?\s*$")
CODE_SUFFIXES = (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".rs", ".go", ".c", ".cpp", ".java", ".sh", ".v", ".sv", ".rb")


def trivial_reason(cmd):
    segs = [x for x in re.split(r"&&|;|\|\|", cmd) if x.strip()]
    if any(re.search(pt, cmd) for pt in DRYRUN):
        return "a dry run or version/help call proves nothing about behaviour"
    if segs and all(any(re.search(pt, x) for pt in TRIVIAL) for x in segs):
        return "it only checks that a file exists or prints text; it does not exercise the system"
    return ""


def id_variants(rid):
    out = {rid, rid.replace("-", "_"), rid.replace("-", "")}
    m = re.fullmatch(r"R-(\d+)", rid)
    if m:
        out.add(f"R{int(m.group(1))}")
    return out


def referenced_files(cmd):
    try:
        toks = shlex.split(cmd)
    except ValueError:
        toks = cmd.split()
    out = []
    for t in toks:
        t = t.strip("\"'")
        if not t or t.startswith("-") or ("/" not in t and "." not in t):
            continue
        pth = ROOT / t
        if pth.is_file():
            out.append(pth)
        elif pth.is_dir():
            out += [f for f in list(pth.rglob("*"))[:400] if f.is_file() and f.suffix in CODE_SUFFIXES]
    return out


def traced(cmd, r):
    """The command (or a file it names) mentions the requirement id or one of its keywords."""
    ids = id_variants(r["id"])
    if any(i in cmd for i in ids):
        return True
    keys = [k.lower() for k in r.get("keywords", []) if k]
    for f in referenced_files(cmd):
        try:
            text = f.read_text(errors="ignore")
        except Exception:
            continue
        if any(i in text for i in ids):
            return True
        # a keyword must START a word (camelCase and snake_case are split): "stream" matches "streams" and test_streams_ok, "sse" does not match "assert"
        norm = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).lower().replace("_", " ").replace("-", " ")
        if any(re.search(r"(?<![a-z0-9])" + re.escape(k), norm) for k in keys):
            return True
    return False


def check_allowed(cmd, r, probe):
    """Return '' if the evidence may count as verification, else the reason it may not."""
    if MASKED.search(cmd):
        return ("refused: this check cannot fail (true, exit 0, echo, '|| true'). Use a command that exercises the real system "
                "and exits non-zero when it is wrong: a test target, a curl against the running service, a query on the data.")
    why = trivial_reason(cmd)
    if why:
        return f"refused: {why}."
    if r.get("umbrella"):
        return ""
    if probe:
        if len(probe.strip()) < 15:
            return "refused: --probe needs a real reason (what behaviour this command shows)."
        return ""
    if SUITE_ONLY.match(cmd):
        return ("refused: a whole-suite command is not evidence for one requirement. Run the specific test file or filter that covers it, "
                "or mark the requirement --umbrella when it is created.")
    if not traced(cmd, r):
        return (f"refused: the command is not traced to {r['id']}. Name a test file or filter that mentions {r['id']} or one of its keywords "
                f"{r.get('keywords') or '(none set)'}, tag the test with the id, or pass --probe '<why this shows real behaviour>'.")
    return ""


def head():
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def run_check(cmd, timeout):
    """Run a check command. Returns (exit code, seconds, output tail lines, sha1 of the tail)."""
    t0 = time.time()
    try:
        p = subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        rc, out = p.returncode, (p.stdout + p.stderr).strip().splitlines()
    except subprocess.TimeoutExpired:
        rc, out = 124, [f"timeout after {timeout}s"]
    tail = out[-8:]
    return rc, time.time() - t0, tail, hashlib.sha1("\n".join(tail).encode()).hexdigest()[:10]


def cmd_add(a):
    d = load()
    who = ""
    try:  # team mode: R-<name>-001, so two people adding requirements at once never collide
        if (ROOT / ".kit" / "team.json").exists():
            who = re.sub(r"[^a-z0-9]", "", (ROOT / ".kit" / "me").read_text().strip().lower())
    except OSError:
        pass
    pre = f"R-{who}-" if who else "R-"
    ids = [int(m.group(1)) for r in d["requirements"] if (m := re.fullmatch(re.escape(pre) + r"(\d+)", r["id"]))]
    rid = a.id or f"{pre}{(max(ids) + 1 if ids else 1):03d}"
    if any(r["id"] == rid for r in d["requirements"]):
        sys.exit(f"{rid} already exists")
    r = {"id": rid, "text": a.text.strip(), "source": a.source, "tasks": [t for t in (a.tasks or "").split(",") if t],
         "keywords": [k.strip() for k in (getattr(a, "keywords", "") or "").split(",") if k.strip()],
         "umbrella": bool(getattr(a, "umbrella", False)),
         "status": "planned", "evidence": {"class": "UNTESTED", "check": "", "probe": "", "verified_at": "", "verified_by": "", "note": ""},
         "history": []}
    log(r, "planned", "agent", "added")
    d["requirements"].append(r)
    save(d)
    print(f"{rid} added: {r['text']}")


def cmd_add_many(a):
    """Many requirements in one call (tailoring used one call each: 10 for a 10-requirement project).
    Lines on stdin or --file:  text | source | T1,T2 | kw1,kw2 | umbrella    (fields 3 to 5 are optional)"""
    src = open(a.file).read() if a.file else sys.stdin.read()
    n = 0
    for line in src.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        f = [x.strip() for x in line.split("|")]
        if len(f) < 2 or not f[0] or not f[1]:
            sys.exit(f"bad line (need: text | source | tasks): {line}")
        cmd_add(argparse.Namespace(text=f[0], source=f[1], tasks=f[2] if len(f) > 2 else "", id=None,
                                   keywords=f[3] if len(f) > 3 else "", umbrella=len(f) > 4 and f[4].lower() == "umbrella"))
        n += 1
    print(f"{n} requirements added")


def cmd_set(a):
    d = load()
    r = find(d, a.id)
    if a.status == "verified":
        sys.exit("use the verify command: verified needs a check that actually ran")
    if a.status == "dropped" and a.approved_by != "human":
        sys.exit("dropping a requirement needs --approved-by human (the human said so)")
    if a.status == "deviated" and not a.note:
        sys.exit("deviated needs --note: what differs from the literal request, and why")
    r["status"] = a.status
    if a.status in ("claimed", "in-progress", "planned"):
        r["evidence"].update({"class": "UNTESTED", "verified_at": "", "verified_by": ""})
    if a.tasks:
        r["tasks"] = [t for t in a.tasks.split(",") if t]
    if getattr(a, "keywords", None):
        r["keywords"] = [k.strip() for k in a.keywords.split(",") if k.strip()]
    log(r, a.status, a.approved_by or "agent", a.note or "")
    save(d)
    print(f"{a.id} -> {a.status}")


def verify_one(d, rid, klass, check=None, human=None, probe=None, note=None, timeout=600, quiet=False):
    """Run the check and record the result on the requirement. True when it is now verified. Does not save."""
    r = find(d, rid)
    ev = {}
    if check:
        why = check_allowed(check, r, probe)
        if why:
            print(f"{rid}: {why}")
            return False
        rc, secs, tail, sha = run_check(check, timeout)
        if rc != 0:
            r["status"] = "claimed"
            r["evidence"].update({"class": "UNTESTED", "check": check, "note": f"check failed (exit {rc})"})
            log(r, "claimed", "ledger", f"verify failed: {check}")
            print(f"{rid}: check FAILED (exit {rc}); stays 'claimed'\n" + "\n".join(tail))
            return False
        by = "ledger-run"
        ev = {"exit": rc, "seconds": round(secs, 1), "commit": head(), "output_sha": sha}
        if not quiet:
            print("\n".join(tail))
    elif human:
        by, check = "human-attested", f"human: {human}"
        ev = {"commit": head()}
    else:
        print(f"{rid}: verify needs --check <command> (it will be run) or --human <what the human saw>")
        return False
    r["status"] = "verified"
    r["evidence"] = {"class": klass, "check": check, "probe": probe or "", "verified_at": now(), "verified_by": by, "note": note or "", **ev}
    log(r, "verified", by, f"{klass}: {check}")
    flag = "" if klass == "REAL" else f"  (class {klass}: the gate counts this as a GAP until real-path evidence exists)"
    if by == "human-attested":
        flag += "  (attested by the human, not machine-checked: the summary lists it apart)"
    print(f"{rid} verified by {by}{flag}")
    return True


def cmd_verify(a):
    d = load()
    ok = verify_one(d, a.id, a.klass, a.check, a.human, a.probe, a.note, a.timeout)
    save(d)
    if ok:
        nudge()
    sys.exit(0 if ok else 1)


def cmd_verify_all(a):
    mp = Path(a.map)
    if not mp.exists():
        sys.exit(f"no map file {mp}: a JSON list of {{id, check, class, probe?}}")
    d = load()
    good = bad = 0
    for it in json.loads(mp.read_text()):
        ok = verify_one(d, it["id"], it.get("class", "REAL"), it.get("check"), it.get("human"), it.get("probe"), it.get("note"), quiet=True)
        good += ok
        bad += (not ok)
    save(d)
    print(f"verify-all: {good} verified, {bad} not verified")
    sys.exit(1 if bad else 0)


def cmd_reverify(a):
    """Re-run every recorded check. A check that fails now demotes the requirement: verified must stay true."""
    d = load()
    bad = done = skipped = 0
    for r in d["requirements"]:
        e = r["evidence"]
        if r["status"] != "verified" or (a.id and r["id"] != a.id):
            continue
        if e.get("verified_by") != "ledger-run":
            skipped += 1
            continue
        rc, secs, tail, sha = run_check(e["check"], a.timeout)
        done += 1
        if rc != 0:
            bad += 1
            r["status"] = "claimed"
            e.update({"class": "UNTESTED", "note": f"REGRESSED: exit {rc} at {head() or 'no commit'}", "verified_at": "", "verified_by": ""})
            log(r, "claimed", "ledger", f"reverify failed: {e['check']}")
            print(f"{r['id']}: REGRESSED (exit {rc}): {' | '.join(tail)[:160]}")
        else:
            e.update({"exit": 0, "seconds": round(secs, 1), "commit": head(), "output_sha": sha, "verified_at": now()})
    save(d)
    print(f"reverify: {done} checks re-run, {bad} regressed, {skipped} human-attested skipped (cannot be re-run)")
    sys.exit(1 if bad else 0)


def cmd_list(a):
    for r in load()["requirements"]:
        if a.status and r["status"] != a.status:
            continue
        ev = r["evidence"]["class"]
        print(f"{r['id']:7} {r['status']:12} {ev:10} tasks={','.join(r['tasks']) or '-':14} {r['text'][:90]}")


def summary(d=None):
    d = d or load()
    by_status, by_class = {}, {}
    for r in d["requirements"]:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
        if r["status"] == "verified":
            by_class[r["evidence"]["class"]] = by_class.get(r["evidence"]["class"], 0) + 1
    return by_status, by_class


def attested(d=None):
    """Ids verified only by a human statement (not re-runnable)."""
    d = d or load()
    return [r["id"] for r in d["requirements"] if r["status"] == "verified" and r["evidence"].get("verified_by") == "human-attested"]


def in_scope(r, scope):
    """scope None = everything. Otherwise requirements with a task id starting with the scope prefix (e.g. 'M1-'), or with no task."""
    if not scope:
        return True
    return any(t.startswith(scope) for t in r["tasks"]) or not r["tasks"]


def weak_evidence(d=None):
    """Verified entries whose evidence would be refused today (trivial, whole-suite, untraced, or one check shared by many rows)."""
    d = d or load()
    out = []
    count = {}
    for r in d["requirements"]:
        if r["status"] == "verified" and r["evidence"]["check"] and not r.get("umbrella"):
            count[r["evidence"]["check"]] = count.get(r["evidence"]["check"], 0) + 1
    for r in d["requirements"]:
        if r["status"] != "verified":
            continue
        e = r["evidence"]
        chk = e["check"]
        if e.get("verified_by") == "human-attested":
            continue
        why = trivial_reason(chk)
        if why:
            out.append(f"{r['id']} weak evidence: `{chk[:50]}`: {why}")
        elif not r.get("umbrella") and not e.get("probe") and (SUITE_ONLY.match(chk) or not traced(chk, r)):
            out.append(f"{r['id']} evidence not traced to the requirement: `{chk[:50]}`")
        elif count.get(chk, 0) > 2 and not r.get("umbrella"):
            out.append(f"{r['id']} shares one check with {count[chk] - 1} other requirements: `{chk[:50]}`")
    return out


def gaps(d=None, scope=None):
    """(gap strings, number of unfinished requirements outside the scope). scope='M1-' limits blame to that milestone."""
    d = d or load()
    out = []
    later = 0
    for r in d["requirements"]:
        if not in_scope(r, scope):
            if r["status"] in ("planned", "in-progress", "claimed"):
                later += 1
            continue
        s, ev = r["status"], r["evidence"]["class"]
        if s in ("planned", "in-progress"):
            out.append(f"{r['id']} not done ({s}): {r['text'][:70]}")
        elif s == "claimed":
            out.append(f"{r['id']} claimed but NOT verified: {r['text'][:70]}")
        elif s == "deviated":
            out.append(f"{r['id']} DEVIATES from the request: {r['text'][:60]} ({r['history'][-1]['note'][:60]})")
        elif s == "verified" and ev != "REAL":
            out.append(f"{r['id']} verified only as {ev} (not the real path): {r['text'][:60]}")
    ids_in_scope = {r["id"] for r in d["requirements"] if in_scope(r, scope)}
    out.extend(w for w in weak_evidence(d) if w.split(" ")[0] in ids_in_scope)
    return out, later


def backlog_ids():
    if not BACKLOG.exists():
        return set()
    ids = set()
    for line in BACKLOG.read_text().splitlines():
        if line.startswith("|"):
            cell = line.split("|")[1].strip()
            if cell and not set(cell) <= set("-: ") and cell.lower() != "id":
                ids.add(cell)
    return ids


def trace(d=None):
    d = d or load()
    bl = backlog_ids()
    problems = []
    used = set()
    for r in d["requirements"]:
        if r["status"] == "dropped":
            continue
        if not r["tasks"]:
            problems.append(f"{r['id']} has no backlog task: {r['text'][:70]}")
        for t in r["tasks"]:
            used.add(t)
            if t not in bl:
                problems.append(f"{r['id']} points at {t}, which is not in docs/BACKLOG.md")
    orphans = sorted(bl - used)
    return problems, orphans


def cmd_audit(_a):
    w = weak_evidence()
    for x in w:
        print("WEAK:", x)
    print(f"evidence audit: {len(w)} weak or untraced checks")
    sys.exit(1 if w else 0)


def cmd_trace(_a):
    d = load()
    if not d["requirements"]:
        print("ledger is empty: add every requirement from the brief, every agreed answer and every page or feature list item")
        sys.exit(1)
    problems, orphans = trace(d)
    for p in problems:
        print("UNMAPPED:", p)
    for o in orphans:
        print(f"ORPHAN task (no requirement asks for it, an unrequested extra?): {o}")
    print(f"trace: {len(d['requirements'])} requirements, {len(problems)} unmapped, {len(orphans)} orphan tasks")
    sys.exit(1 if problems else 0)


def cmd_render(_a):
    d = load()
    rows = ["# Requirements ledger (generated from docs/requirements.json: edit with tools/ledger.py, never by hand)", "",
            "| id | requirement | source | tasks | status | evidence class | check | verified by |", "|---|---|---|---|---|---|---|---|"]
    for r in d["requirements"]:
        e = r["evidence"]
        rows.append(f"| {r['id']} | {r['text']} | {r['source']} | {', '.join(r['tasks'])} | {r['status']} | {e['class']} | {e['check'][:60]} | {e['verified_by']} |")
    bs, bc = summary(d)
    rows += ["", f"Status counts: {bs}. Verified by class: {bc}."]
    VIEW.write_text("\n".join(rows) + "\n")
    print(f"wrote {VIEW.relative_to(ROOT)}")


def cmd_summary(_a):
    bs, bc = summary()
    total = sum(bs.values())
    print(f"{total} requirements; status {bs}; verified by class {bc}")
    at = attested()
    if at:
        print(f"human-attested (not machine-checked): {len(at)} of them: {', '.join(at)}")
    g, later = gaps()
    for x in g:
        print("GAP:", x)
    nudge()
    sys.exit(1 if g else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add"); p.add_argument("--text", required=True); p.add_argument("--source", required=True)
    p.add_argument("--id"); p.add_argument("--tasks"); p.add_argument("--keywords"); p.add_argument("--umbrella", action="store_true")
    p.set_defaults(f=cmd_add)
    p = sub.add_parser("add-many"); p.add_argument("--file"); p.set_defaults(f=cmd_add_many)
    p = sub.add_parser("set"); p.add_argument("id"); p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--note"); p.add_argument("--tasks"); p.add_argument("--keywords"); p.add_argument("--approved-by"); p.set_defaults(f=cmd_set)
    p = sub.add_parser("verify"); p.add_argument("id"); p.add_argument("--class", dest="klass", required=True, choices=CLASSES[:3])
    p.add_argument("--check"); p.add_argument("--human"); p.add_argument("--probe"); p.add_argument("--note")
    p.add_argument("--timeout", type=int, default=600); p.set_defaults(f=cmd_verify)
    p = sub.add_parser("verify-all"); p.add_argument("--map", default="docs/verify-map.json"); p.set_defaults(f=cmd_verify_all)
    p = sub.add_parser("reverify"); p.add_argument("--id"); p.add_argument("--timeout", type=int, default=600); p.set_defaults(f=cmd_reverify)
    p = sub.add_parser("list"); p.add_argument("--status"); p.set_defaults(f=cmd_list)
    sub.add_parser("summary").set_defaults(f=cmd_summary)
    sub.add_parser("trace").set_defaults(f=cmd_trace)
    sub.add_parser("audit").set_defaults(f=cmd_audit)
    sub.add_parser("render").set_defaults(f=cmd_render)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
