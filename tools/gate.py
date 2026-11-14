#!/usr/bin/env python3
"""gate.py - milestone and release gates that measure instead of claim.

  python3 tools/gate.py gate --name M3 [--run] [--smoke] [--wiring] [--no-reverify] [--soft] [--no-write]
  python3 tools/gate.py gate --release --run --smoke --wiring        the full gate: every requirement, the size target, smoke checks
  A milestone gate (--name M3) judges the requirements whose tasks start with "M3-"; later ones are counted, not blamed.
  Any other name (tailoring, final, ...) and --release judge everything.
  python3 tools/gate.py loc                 lines of code, source versus tests (non-blank, non-comment)
  python3 tools/gate.py baseline            record the current size of an existing repository (kit adopt does it); targets.loc_added counts from here

Reads kit.json:  commands {lint,test,e2e}, targets {loc: N (minimum), loc_max: N (maximum), loc_basis: total|source, loc_added: N, ...}, globs {tests:[..], exclude:[..]},
                 rules {max_file_lines}, gate {min_test_ratio}, smoke {...}
and docs/requirements.json (tools/ledger.py). Appends a report to docs/GATES.md.
With --run it also re-runs every ledger check (a verified requirement whose check now fails is demoted).
Tokens come from tools/usage.py (agy transcripts); without them the report says "not measured".
The report opens with KNOWN GAPS. It says PASS only when there are none. Unmeasured values say "not measured".
Exit code 1 while gaps exist (use --soft to always exit 0).
"""
import argparse
import fnmatch
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
try:
    import usage  # noqa: E402
except Exception:  # tokens then say "not measured"
    usage = None

HASH = {".py", ".sh", ".yml", ".yaml", ".toml", ".rb", ".mk", ".cfg", ".ini", ".tcl"}
SLASH = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".c", ".h", ".cc", ".cpp", ".hpp", ".go", ".rs", ".css",
         ".scss", ".kt", ".swift", ".v", ".sv", ".svh", ".vhd", ".cs", ".php", ".dart", ".vue", ".svelte"}
SQL = {".sql"}
ASM = {".s", ".asm"}
SKIP_DIRS = {"node_modules", ".venv", "venv", "dist", "build", ".git", "__pycache__", ".kit", ".agents", ".opencode",
             "docs", "TAILOR", "tools", ".mypy_cache", ".pytest_cache", ".ruff_cache", "coverage", "target", ".next"}
TEST_DIRS = {"tests", "test", "__tests__", "e2e", "spec"}
TEST_NAMES = ("test_*", "*_test.*", "*.test.*", "*.spec.*", "conftest.py")


def cfg():
    p = ROOT / "kit.json"
    return json.loads(p.read_text()) if p.exists() else {}


def is_test(rel, extra):
    parts = rel.parts
    if any(x in TEST_DIRS for x in parts[:-1]):
        return True
    name = parts[-1]
    return any(fnmatch.fnmatch(name, n) for n in TEST_NAMES) or any(fnmatch.fnmatch(rel.as_posix(), g) for g in extra)


def count_lines(path):
    ext = path.suffix.lower()
    try:
        text = path.read_text(errors="ignore")
    except Exception:
        return 0, 0
    phys = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    if ext in SLASH:
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        marker = "//"
    elif ext in HASH or path.name == "Makefile":
        marker = "#"
    elif ext in SQL:
        marker = "--"
    elif ext in ASM:
        marker = ";"
    else:
        return 0, phys
    n = 0
    for line in text.splitlines():
        s = line.strip()
        if s and not s.startswith(marker):
            n += 1
    return n, phys


def measure(c):
    extra_tests = c.get("globs", {}).get("tests", [])
    exclude = c.get("globs", {}).get("exclude", [])
    src = tst = 0
    big = []
    limit = c.get("rules", {}).get("max_file_lines")
    for f in ROOT.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(ROOT)
        if any(p in SKIP_DIRS for p in rel.parts[:-1]) or any(fnmatch.fnmatch(rel.as_posix(), g) for g in exclude):
            continue
        if f.suffix.lower() not in HASH | SLASH | SQL | ASM and f.name != "Makefile":
            continue
        n, phys = count_lines(f)
        if is_test(rel, extra_tests):
            tst += n
        else:
            src += n
        if limit and phys > limit:
            big.append(f"{rel.as_posix()} ({phys} lines)")
    return src, tst, sorted(big)


def sh(cmd, timeout):
    t = time.time()
    try:
        p = subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout + p.stderr).strip().splitlines()
        return p.returncode, time.time() - t, out[-4:]
    except subprocess.TimeoutExpired:
        return 124, time.time() - t, [f"timeout after {timeout}s"]


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def git_metrics(state):
    head = git("rev-parse", "HEAD")
    if not head:
        return None
    prev = state.get("last_commit") or ""
    rng = f"{prev}..HEAD" if prev else "HEAD"
    commits = int(git("rev-list", "--count", rng) or 0)
    subjects = git("log", "--format=%s", rng).splitlines()
    fixes = sum(1 for s in subjects if re.match(r"^(fix|revert)(\(|:|!)", s))
    add = dele = 0
    base = prev or git("hash-object", "-t", "tree", "/dev/null")
    for line in git("diff", "--numstat", base, "HEAD").splitlines():
        a_, d_, _ = (line.split("\t") + ["", "", ""])[:3]
        add += int(a_) if a_.isdigit() else 0
        dele += int(d_) if d_.isdigit() else 0
    return {"head": head, "commits": commits, "fixes": fixes, "added": add, "deleted": dele, "first": not prev}


def cmd_loc(_a):
    s, t, big = measure(cfg())
    print(f"source {s}  tests {t}  total {s + t}  test:source {t / s:.2f}" if s else f"source {s} tests {t}")
    for b in big:
        print("over the file-size rule:", b)


def cmd_baseline(_a):
    s, t, _ = measure(cfg())
    bp = ROOT / ".kit" / "baseline.json"
    bp.parent.mkdir(parents=True, exist_ok=True)
    bp.write_text(json.dumps({"source": s, "tests": t, "commit": git("rev-parse", "--short", "HEAD"),
                              "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}, indent=2) + "\n")
    print(f"baseline recorded: source {s}, tests {t} (.kit/baseline.json)")


def cmd_gate(a):
    c = cfg()
    sp = ROOT / ".kit" / "gate-state.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    gaps, verified, delivered = [], [], []
    ts = datetime.now(timezone.utc)
    # scope: a milestone gate (--name M3) judges its own milestone; --release and any other name judge everything
    scope = None
    if not a.release:
        scope = a.scope or (a.name + "-" if re.fullmatch(r"M\d+", a.name or "") else None)
    release = a.release or scope is None

    # size
    src, tst, big = measure(c)
    total = src + tst
    target = c.get("targets", {}).get("loc")
    delivered.append(f"code: source {src}, tests {tst}, total {total} lines (non-blank, non-comment; docs, tools and generated kit files excluded)")
    if target:
        pct = 100 * total / target
        delivered.append(f"size target (a MINIMUM, source + tests) {target}: {pct:.0f}% reached")
        ms = c.get("targets", {}).get("loc_milestones", {})
        if release and total < target:
            gaps.append(f"below the stated size target: {total} of {target} lines ({pct:.0f}%)")
        elif not release and a.name in ms and total < ms[a.name]:
            gaps.append(f"behind the planned size for {a.name}: {total} of {ms[a.name]} lines")
        elif not release:
            delivered.append("size minimum is judged at the release gate (or set targets.loc_milestones for a per-milestone plan)")
    lmax = c.get("targets", {}).get("loc_max")
    if lmax:  # a ceiling. In the csvtool run "120 lines" was meant as a limit but kit.json had only the minimum, so 179 lines passed.
        basis = c.get("targets", {}).get("loc_basis", "total")
        val = src if basis == "source" else total
        delivered.append(f"size limit (a MAXIMUM, counted on {basis}) {lmax}: {val} lines")
        if val > lmax:
            gaps.append(f"over the stated size limit: {val} of max {lmax} lines ({basis})")
    bp = ROOT / ".kit" / "baseline.json"
    if bp.exists():
        try:
            b = json.loads(bp.read_text())
            added = total - b["source"] - b["tests"]
            delivered.append(f"since adoption (baseline source {b['source']}, tests {b['tests']} at {b.get('commit') or 'no commit'}): {added:+d} lines")
            la = c.get("targets", {}).get("loc_added")
            if la:
                delivered.append(f"size target loc_added {la}: {100 * added / la:.0f}% reached")
                if added < la:
                    gaps.append(f"below the stated added-size target: {added} of {la} new lines ({100 * added / la:.0f}%)")
        except (ValueError, KeyError):
            pass
    other = {k: v for k, v in c.get("targets", {}).items() if k not in ("loc", "loc_added", "loc_max", "loc_basis", "loc_milestones")}
    for k, v in other.items():
        delivered.append(f"target '{k}' = {v}: tracked through the requirements ledger, not auto-measured")
    ratio_min = c.get("gate", {}).get("min_test_ratio", 0.3)
    if src and tst / src < ratio_min:
        gaps.append(f"thin tests: test:source is {tst / src:.2f}, floor {ratio_min}")
    for b in big:
        gaps.append(f"file over the size rule ({c['rules']['max_file_lines']}): {b}")

    # commands
    cmds = c.get("commands", {})
    for name in ("lint", "test", "e2e"):
        cmd = cmds.get(name, "")
        if not cmd:
            gaps.append(f"no '{name}' command configured in kit.json: {name} is untested")
            continue
        if name == "e2e" and cmd and cmd == cmds.get("test"):
            delivered.append("e2e command equals the test command: not run twice. Give e2e its own command (a real browser or HTTP flow) or leave it empty")
            continue
        if not a.run:
            gaps.append(f"'{name}' not run in this gate (use --run): untested claim")
            continue
        rc, secs, tail = sh(cmd, c.get("gate", {}).get("timeout", 900))
        if rc == 0:
            verified.append(f"{name}: `{cmd}` exit 0 in {secs:.0f}s")
        else:
            gaps.append(f"{name} FAILED: `{cmd}` exit {rc}: {' | '.join(tail)[:200]}")

    # ledger (with --run: re-run every recorded check first, so 'verified' cannot go stale)
    if a.run and not a.no_reverify:
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "ledger.py"), "reverify"], cwd=ROOT, capture_output=True, text=True)
        tail = (r.stdout + r.stderr).strip().splitlines()
        if r.returncode == 0 and tail:
            verified.append(tail[-1])
        elif r.returncode != 0:
            gaps.extend("ledger regression: " + l for l in tail[:6])
    d = ledger.load()
    if d["requirements"]:
        bs, bc = ledger.summary(d)
        delivered.append(f"requirements {sum(bs.values())}: {bs}; verified by class {bc}" + (f"; judged now: milestone {a.name}" if scope else "; judged now: all"))
        at = ledger.attested(d)
        if at:
            delivered.append(f"{len(at)} requirements verified only by a human statement (not re-runnable): {', '.join(at)}")
        g, later = ledger.gaps(d, scope)
        gaps.extend(g)
        if later:
            delivered.append(f"{later} planned requirements belong to later milestones (counted, not blamed)")
        problems, orphans = ledger.trace(d)
        gaps.extend("unmapped: " + p for p in problems)
        if orphans:
            delivered.append(f"backlog tasks no requirement asks for (possible extras): {', '.join(orphans)}")
    else:
        gaps.append("requirements ledger is empty: nothing can be called done")

    # smoke and wiring
    sm = c.get("smoke", {})
    if a.smoke:
        if not sm.get("cmd"):
            gaps.append("clean-clone smoke not configured (kit.json smoke.cmd): quickstart untested")
        else:
            r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "smoke.py")], cwd=ROOT, capture_output=True, text=True)
            tail = (r.stdout + r.stderr).strip().splitlines()[-6:]
            if not sm.get("checks"):
                (gaps if release else delivered).append("smoke has no checks: it only proves the ports answer, not that login or the main flow works" if release else "smoke has no checks yet (required at release: add a login or main-flow check)")
            if r.returncode == 0:
                verified.append("clean-clone smoke passed: " + tail[-1] if tail else "clean-clone smoke passed")
            else:
                gaps.append("clean-clone smoke FAILED: " + " | ".join(tail)[:300])
    else:
        gaps.append("clean-clone smoke not run in this gate (use --smoke): quickstart untested")
    if a.wiring:
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "wiring_audit.py")], cwd=ROOT, capture_output=True, text=True)
        out = [l for l in r.stdout.splitlines() if l.strip()]
        if r.returncode == 0:
            verified.append("wiring audit: every service, worker and handler is reachable and started from an entry point")
        else:
            gaps.extend("wiring: " + l for l in out[:8])

    # git, time, tokens
    gm = git_metrics(state)
    if gm:
        ratio = f"{gm['deleted'] / gm['added']:.2f}" if gm["added"] else "n/a"
        delivered.append(f"git since last gate: {gm['commits']} commits ({gm['fixes']} fix commits), +{gm['added']}/-{gm['deleted']} lines, deleted:added {ratio} (rework proxy, not proof)")
    else:
        delivered.append("git: not a repository or no commits: rework not measurable")
    if state.get("last_ts"):
        mins = (ts - datetime.fromisoformat(state["last_ts"])).total_seconds() / 60
        delivered.append(f"wall time since the previous gate: {mins:.0f} min (gate-to-gate, includes human waits)")
    else:
        delivered.append("wall time: first gate, no previous gate to compare")
    measured = None
    if usage is not None:
        try:
            measured = usage.collect(str(ROOT), state.get("last_ts", "").replace("+00:00", "Z"))
        except Exception:
            measured = None
    if measured:
        tt = usage.totals(measured)
        sub = [s for s in measured if s["kind"] == "sub"]
        delivered.append(f"tokens since the previous gate (measured from agy transcripts): {tt['sessions']} sessions ({len(sub)} sub-agents), {tt['calls']} model calls, "
                         f"fresh input {usage.fmt(tt['input'])}, cache reads {usage.fmt(tt['cache_read'])}, output {usage.fmt(tt['output'])}")
    elif a.tokens_in is not None or a.tokens_out is not None:
        delivered.append(f"tokens (reported by the human from the tool counter): in {a.tokens_in}, out {a.tokens_out}")
    else:
        delivered.append("tokens: not measured (no agy transcript found for this project; OpenCode: read /stats and pass --tokens-in/--tokens-out)")

    if usage is not None:
        nl = usage.nudge_line(str(ROOT))
        if nl:
            delivered.append("session: " + nl)
    verdict = "PASS: no known gaps" if not gaps else f"OPEN: {len(gaps)} known gaps. Do not call this milestone or project complete."
    lines = [f"## Gate {a.name} - {ts.isoformat(timespec='seconds')}", "", f"**{verdict}**", "", "### Known gaps and untested claims"]
    lines += [f"- {g}" for g in gaps] or ["- none found by the gate (the gate cannot see what it does not measure)"]
    lines += ["", "### Verified (the gate ran these)"] + ([f"- {v}" for v in verified] or ["- nothing was executed by the gate"])
    lines += ["", "### Delivered (measured)"] + [f"- {x}" for x in delivered] + [""]
    report = "\n".join(lines)
    print(report)
    if not a.no_write:
        gp = ROOT / "docs" / "GATES.md"
        gp.parent.mkdir(parents=True, exist_ok=True)
        if not gp.exists():
            gp.write_text("# Gate log (written by tools/gate.py: gaps first, measured values only)\n\n")
        with gp.open("a") as f:
            f.write(report + "\n")
        sp.parent.mkdir(parents=True, exist_ok=True)
        state.setdefault("first_ts", ts.isoformat(timespec="seconds"))
        state.update({"last_ts": ts.isoformat(timespec="seconds"), "last_commit": gm["head"] if gm else ""})
        sp.write_text(json.dumps(state, indent=2) + "\n")
    sys.exit(0 if (not gaps or a.soft) else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate")
    g.add_argument("--name", default="gate")
    g.add_argument("--run", action="store_true", help="run the lint, test and e2e commands from kit.json")
    g.add_argument("--smoke", action="store_true", help="run the clean-clone smoke test")
    g.add_argument("--wiring", action="store_true", help="run the wiring audit")
    g.add_argument("--no-reverify", action="store_true", help="do not re-run the ledger checks")
    g.add_argument("--release", action="store_true", help="judge every requirement and the full size target")
    g.add_argument("--scope", help="requirement task-id prefix to judge, e.g. M2-")
    g.add_argument("--tokens-in", type=int)
    g.add_argument("--tokens-out", type=int)
    g.add_argument("--soft", action="store_true")
    g.add_argument("--no-write", action="store_true")
    g.set_defaults(f=cmd_gate)
    sub.add_parser("loc").set_defaults(f=cmd_loc)
    sub.add_parser("baseline").set_defaults(f=cmd_baseline)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
