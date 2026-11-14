#!/usr/bin/env python3
"""check.py - validate a kit project. Run from the project root: python3 tools/check.py
Exit code 1 if any FAIL."""
import json
import re
import subprocess
import sys
from pathlib import Path

_args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(_args[0]) if _args else Path.cwd()
fails, warns = [], []

def check_brief():
    """python3 tools/check.py --brief : is docs/BRIEF.md filled in? COMPLETE lets the tailor skill skip the long interview."""
    p = ROOT / "docs" / "BRIEF.md"
    if not p.exists():
        print("BRIEF: MISSING (docs/BRIEF.md): the tailor skill shows the template and interviews")
        return 1
    items, cur = {}, None
    for line in p.read_text().splitlines():
        m = re.match(r"^##\s*(\d{1,2})\.\s+(.*)$", line)
        if m:
            cur = int(m.group(1))
            items[cur] = []
        elif cur and not line.startswith("#"):
            items[cur].append(line.strip())
    unknown = []
    for n in range(1, 11):
        txt = " ".join(x for x in items.get(n, []) if x).strip()
        if not txt or txt in ("?", "??") or txt.endswith("?") or re.fullmatch(r"(?i)tbd|todo|\.\.\.", txt) or re.search(r"<[^>]*>", txt):
            unknown.append(n)
    size = ""
    t7 = " ".join(items.get(7, [])).strip().lower()
    m = re.match(r"([1-4])\b", t7) or re.search(r"\b([1-4])\s*(people|persons|members|devs|of us)", t7) or ("solo" in t7 or "only me" in t7) and re.match(r"(1)", "1")
    if m:
        size = m.group(1)
    if unknown:
        print(f"BRIEF: INCOMPLETE, unknown items: {', '.join(map(str, unknown))} (the tailor skill interviews only these)")
        return 1
    print(f"BRIEF: COMPLETE (10 of 10 items filled; team size {size or 'not stated: the tailor skill asks'})")
    return 0


if "--brief" in sys.argv:
    sys.exit(check_brief())

def boot():
    """python3 tools/check.py --boot : everything tailoring Phase 0 needs, in ONE call (it used to take about ten, and in a real
    run the agent also read gen.py and check.py, 11k tokens, to find out what this prints)."""
    def rd(p):
        try:
            return (ROOT / p).read_text()
        except OSError:
            return ""
    a = rd("AGENTS.md").splitlines()
    print("kit project:", " | ".join(x for x in a[:2]))
    sk = [d for d in (ROOT / ".agents" / "skills").glob("*") if d.is_dir()] if (ROOT / ".agents" / "skills").exists() else []
    ag = [d for d in (ROOT / ".agents" / "agents").glob("*") if d.is_dir()] if (ROOT / ".agents" / "agents").exists() else []
    lib = sorted(p.name for p in (ROOT / ".kit" / "library").rglob("*") if p.is_dir() and (p / "SKILL.md").exists()) if (ROOT / ".kit" / "library").exists() else []
    print(f"active: {len(sk)} skills, {len(ag)} agents; library (inactive): {', '.join(lib) or 'none'}")
    check_brief()
    dec = rd("docs/DECISIONS.md")
    print("tailoring: " + ("LOCKED: decisions are frozen, resume at Phase 4 (plan artifacts)" if "| LOCK |" in dec else "not locked yet"
                           + (" (decisions recorded: %d)" % len(re.findall(r"^\| D-\d+", dec, re.M)) if "| D-" in dec else "")))
    try:
        tm = json.loads(rd(".kit/tools-map.json"))
        prof = tm.get("agy_profile")
        names = tm.get("agy_profiles", {}).get(prof) if prof else tm.get("agy")
        print("agy only (Claude Code, OpenCode, Codex: skip this line): tool names this kit expects (profile %s): " % prof
              + "; ".join(f"{k}={'/'.join(v)}" for k, v in (names or {}).items() if v)
              + "\n  -> in agy compare with YOUR tool list now; if one differs, set agy_profile or edit the name, then python3 tools/gen.py (never read gen.py to find out)")
        cl = (ROOT / "CLAUDE.md").exists() and (ROOT / ".claude" / "settings.json").exists()
        print("Claude Code: " + ("CLAUDE.md, .claude/agents, .claude/skills, .claude/settings.json (hooks) present" if cl else "files missing: python3 tools/gen.py"))
    except Exception as e:
        print("tools-map unreadable:", e)
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(ROOT)], capture_output=True, text=True)
    for l in r.stdout.splitlines():
        if l.startswith("  FAIL") or l.startswith("  warn") or l.startswith("RESULT"):
            print("check:", l.strip())
    g = subprocess.run([sys.executable, str(ROOT / "tools" / "gen.py"), "--check", str(ROOT)], capture_output=True, text=True)
    print((g.stdout.strip().splitlines() or ["(no output)"])[-1][:160], "(exit %d)" % g.returncode)
    if (ROOT / ".kit" / "team.json").exists():
        try:
            t = json.loads(rd(".kit/team.json"))
            print(f"team: {t.get('mode', 'branch')} mode, people {', '.join(t['members'])}; this machine: {rd('.kit/me').strip() or 'not set (skill team-build asks)'}")
        except Exception:
            print("team: .kit/team.json unreadable")
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import usage
        print("session:", usage.nudge_line(str(ROOT)) or "context ok (or not measured)")
    except Exception:
        pass
    return 0


if "--boot" in sys.argv:
    sys.exit(boot())


def ok(m):
    print("  ok    " + m)


def fail(m):
    fails.append(m)
    print("  FAIL  " + m)


def warn(m):
    warns.append(m)
    print("  warn  " + m)


def front(text):
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return None, text
    meta = {}
    lines = m.group(1).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line[0] in " \t#":
            continue  # nested keys (metadata:) are not top-level
        k, _, v = line.partition(":")
        v = v.strip()
        if v in (">", "|", ">-", "|-"):
            parts = []
            while i < len(lines) and (lines[i].startswith(" ") or not lines[i].strip()):
                parts.append(lines[i].strip())
                i += 1
            v = " ".join(p for p in parts if p)
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        meta[k.strip()] = v
    return meta, m.group(2)


ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}

print(f"Checking {ROOT}")

# ---- kit.json + AGENTS.md
print("Kit")
kj = ROOT / "kit.json"
if kj.exists():
    try:
        kit = json.loads(kj.read_text())
        ok(f"kit.json profile={kit.get('profile')} evolve={kit.get('evolve')} max_parallel={kit.get('max_parallel')}")
    except Exception as e:
        fail(f"kit.json invalid: {e}")
else:
    fail("kit.json missing")
am = ROOT / "AGENTS.md"
if am.exists():
    t = am.read_text()
    first = t.splitlines()[0] if t else ""
    if first in ("MODE: LEARN", "MODE: BUILD", "MODE: HACKATHON"):
        ok(f"first line '{first}'")
    else:
        fail(f"AGENTS.md first line must be 'MODE: LEARN', 'MODE: BUILD' or 'MODE: HACKATHON' (got '{first}')")
    second = t.splitlines()[1] if len(t.splitlines()) > 1 else ""
    if second.startswith("STYLE:"):
        ok(second)
    else:
        warn("AGENTS.md second line should be 'STYLE: ponytail=... caveman=... adhd=...'")
    third = t.splitlines()[2] if len(t.splitlines()) > 2 else ""
    if third in ("AUTONOMY: ask", "AUTONOMY: defaults"):
        ok(third)
    elif third.startswith("AUTONOMY:"):
        fail(f"AGENTS.md third line must be 'AUTONOMY: ask' or 'AUTONOMY: defaults' (got '{third}')")
    elif first in ("MODE: LEARN", "MODE: BUILD"):
        warn("AGENTS.md third line should be 'AUTONOMY: ask' (older kit: treated as ask)")
    n = len(t.encode())
    if n >= 24000:
        fail(f"AGENTS.md {n} bytes: over Antigravity's documented 24,000 byte limit")
    elif n > 4500:
        warn(f"AGENTS.md {n} bytes: costs tokens every turn, aim under 4,500")
    else:
        ok(f"AGENTS.md {n} bytes")
else:
    fail("AGENTS.md missing")

# ---- shadow files (Zed uses the first match from its list)
print("Zed shadow files")
shadow = [".rules", ".cursorrules", ".windsurfrules", ".clinerules", ".github/copilot-instructions.md", "AGENT.md"]
hit = [s for s in shadow if (ROOT / s).exists()]
if hit:
    fail("Zed Agent would load these INSTEAD of AGENTS.md: " + ", ".join(hit))
else:
    ok("none")

# ---- skills
print("Skills (.agents/skills)")
sd = ROOT / ".agents" / "skills"
names, desc_chars = [], 0
if sd.exists():
    for d in sorted(p for p in sd.iterdir() if p.is_dir()):
        f = d / "SKILL.md"
        if not f.exists():
            fail(f"{d.name}: SKILL.md missing")
            continue
        meta, body = front(f.read_text())
        if meta is None:
            fail(f"{d.name}: frontmatter missing")
            continue
        nm, ds = meta.get("name", ""), meta.get("description", "")
        probs = []
        if nm != d.name:
            probs.append(f"name '{nm}' != folder")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", nm) or len(nm) > 64:
            probs.append("bad name format")
        if not ds or len(ds) > 1024:
            probs.append("description missing or >1024 chars")
        extra = sorted(set(meta) - ALLOWED_KEYS)
        if extra:
            probs.append("frontmatter fields outside the Agent Skills spec: " + ", ".join(extra))
        nl = len(body.splitlines())
        if nl > 500:
            probs.append(f"{nl} lines (spec recommends under 500)")
        elif nl > 150:
            warn(f"{nm or d.name}: {nl} lines is long; it is loaded in full when used")
        if len(ds) > 200:
            warn(f"{nm or d.name}: description is {len(ds)} chars; every model call pays for it, keep it under 200")
        if not re.search(r"\b[Uu]se\b", ds):
            warn(f"{nm or d.name}: description has no 'Use ...' trigger phrase (agents may not pick it)")
        if probs:
            fail(f"{d.name}: " + "; ".join(probs))
        else:
            names.append(nm)
            desc_chars += len(nm) + len(ds)
    ok(f"{len(names)} valid skills; description overhead ~{desc_chars // 4} tokens per request")
    if desc_chars // 4 > 1100:
        warn("skill descriptions exceed ~1100 tokens, paid on every model call: shorten them or move skills to the library (tools/lib.py)")
else:
    fail(".agents/skills missing")

# ---- library (inactive items)
lib_s = ROOT / ".kit" / "library" / "skills"
lib_a = ROOT / ".kit" / "library" / "agents-src"
ns = len(list(lib_s.glob("*/SKILL.md"))) if lib_s.exists() else 0
na = len(list(lib_a.glob("*.md"))) if lib_a.exists() else 0
print("Library (inactive, zero token cost)")
ok(f"{ns} skills and {na} agents available: python3 tools/lib.py list")

# ---- agents + drift
print("Agents")
src = ROOT / ".kit" / "agents-src"
if src.exists():
    ok(f"{len(list(src.glob('*.md')))} agent sources")
    gen = ROOT / "tools" / "gen.py"
    if gen.exists():
        r = subprocess.run([sys.executable, str(gen), "--check", str(ROOT)], capture_output=True, text=True)
        for line in r.stdout.strip().splitlines():
            print("        " + line)
        if r.returncode != 0:
            fail("generated agent/MCP files are out of sync: run python3 tools/gen.py")
        else:
            ok("generated files in sync")
else:
    fail(".kit/agents-src missing")

# ---- gate configuration (what the milestone gate can and cannot measure)
print("Gate configuration")
try:
    kj = json.loads((ROOT / "kit.json").read_text())
    for need in ("targets", "commands", "globs", "rules", "gate", "smoke", "wiring"):
        if need not in kj:
            warn(f"kit.json has no '{need}' block (older kit): the gate cannot use it")
    cm = kj.get("commands", {})
    tailored = False
    if (ROOT / "AGENTS.md").exists():
        proj = (ROOT / "AGENTS.md").read_text().split("# Project", 1)[-1].split("# Commands", 1)[0]
        tailored = bool(proj.strip()) and not proj.strip().startswith("(empty")
    for k in ("lint", "test"):
        if tailored and not cm.get(k):
            warn(f"project is tailored but kit.json commands.{k} is empty: the gate lists {k} as untested")
    if tailored and not kj.get("smoke", {}).get("cmd"):
        warn("project is tailored but kit.json smoke.cmd is empty: the clean-clone quickstart test cannot run")
    rl = ROOT / "docs" / "requirements.json"
    if rl.exists():
        rq = json.loads(rl.read_text())
        ok(f"requirements ledger: {len(rq.get('requirements', []))} requirements")
    elif tailored:
        warn("project is tailored but docs/requirements.json does not exist: nothing can be verified")
    lim = kj.get("session", {}).get("max_context_tokens")
    if lim is not None and not (isinstance(lim, int) and (lim == 0 and kj.get("profile") == "hackathon" or 10000 <= lim <= 500000)):
        warn("kit.json session.max_context_tokens should be an integer between 10000 and 500000")
    for t in ("ledger.py", "gate.py", "smoke.py", "wiring_audit.py", "usage.py", "team.py", "note.py") + ("claude_hook.py",) + (("keepalive.py", "agy_allow.py", "alert.py") if kj.get("profile") == "hackathon" else ()):
        if not (ROOT / "tools" / t).exists():
            fail(f"tools/{t} missing")
except Exception as e:
    fail(f"gate configuration: {e}")

# ---- JSON validity
print("JSON")
_claude_on = True
try:
    _claude_on = json.loads((ROOT / ".kit" / "tools-map.json").read_text()).get("claude", {}).get("enabled", True)
except Exception:
    pass
for rel in ("opencode.json", ".agents/mcp_config.json", ".kit/tools-map.json", ".kit/mcp-servers.json") + ((".mcp.json", ".claude/settings.json") if _claude_on else ()):
    p = ROOT / rel
    if not p.exists():
        fail(f"{rel} missing")
        continue
    try:
        json.loads(p.read_text())
        ok(rel)
    except Exception as e:
        fail(f"{rel}: {e}")

# ---- OpenCode config (layout depends on the installed OpenCode major version)
print("OpenCode config")
try:
    oj = json.loads((ROOT / "opencode.json").read_text())
    mc = oj.get("mcp", {})
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "gen.py"), "--layout", str(ROOT)], capture_output=True, text=True)
    line = r.stdout.strip() or "layout unknown"
    want = "v2" if "layout: v2" in line else "v1"
    (warn if "not found" in line else ok)(line)
    is_v1 = all(isinstance(v, dict) and "type" in v for v in mc.values())
    is_v2 = isinstance(mc.get("servers"), dict) and all(isinstance(v, dict) and "type" in v for v in mc["servers"].values())
    have = "v1" if is_v1 and "servers" not in mc else ("v2" if is_v2 else "unknown")
    if have != want:
        fail(f"opencode.json mcp is the {have} layout but OpenCode needs {want}: run python3 tools/gen.py (a wrong layout can stop OpenCode from starting)")
    else:
        ok(f"opencode.json mcp uses the {want} layout")
    da = oj.get("default_agent")
    if da and not (ROOT / ".opencode" / "agents" / f"{da}.md").exists():
        fail(f"default_agent '{da}' has no agent file")
    elif da:
        ok(f"default_agent={da}")
    else:
        warn("no default_agent: OpenCode opens in its built-in build agent, not the orchestrator")
except Exception as e:
    fail(f"opencode.json check: {e}")

# ---- Claude Code (generated by tools/gen.py; drift is reported under Agents)
if _claude_on:
    print("Claude Code")
    cm_ = ROOT / "CLAUDE.md"
    if not cm_.exists() or not cm_.read_text().startswith("@AGENTS.md"):
        fail("CLAUDE.md missing or does not start with @AGENTS.md: run python3 tools/gen.py")
    else:
        ok("CLAUDE.md imports AGENTS.md")
    a_sk = {d.name for d in (ROOT / ".agents" / "skills").glob("*") if (d / "SKILL.md").exists()} if (ROOT / ".agents" / "skills").exists() else set()
    c_sk = {d.name for d in (ROOT / ".claude" / "skills").glob("*") if (d / "SKILL.md").exists()} if (ROOT / ".claude" / "skills").exists() else set()
    if a_sk != c_sk:
        fail(".claude/skills differs from .agents/skills (" + ", ".join(sorted(a_sk ^ c_sk)[:6]) + "): run python3 tools/gen.py")
    else:
        ok(f"{len(c_sk)} skills mirrored to .claude/skills")
    try:
        cs_ = json.loads((ROOT / ".claude" / "settings.json").read_text())
        hk = cs_.get("hooks", {})
        if "Stop" in hk and "SessionStart" in hk:
            ok("Stop + SessionStart hooks wired (build loop, context after compaction)")
        else:
            warn(".claude/settings.json has no Stop/SessionStart hook: Claude Code may end its turn between tasks")
    except Exception:
        pass
    if (ROOT / ".claude" / "settings.local.json").exists():
        r_ = subprocess.run(["git", "check-ignore", "-q", ".claude/settings.local.json"], cwd=ROOT, capture_output=True)
        if r_.returncode != 0 and (ROOT / ".git").exists():
            warn(".claude/settings.local.json is not gitignored: personal permissions could be committed")

# ---- secrets (cheap scan of the config/doc folders)
print("Secrets")
pat = re.compile(r"(sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{30,}|ghp_[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY)")
leaks = []
for base in ("docs", ".agents", ".kit", "opencode.json", "AGENTS.md", ".claude", "CLAUDE.md", ".mcp.json"):
    p = ROOT / base
    files = [p] if p.is_file() else list(p.rglob("*")) if p.exists() else []
    for f in files:
        if f.is_file() and f.stat().st_size < 400_000:
            try:
                if pat.search(f.read_text()):
                    leaks.append(str(f.relative_to(ROOT)))
            except Exception:
                pass
if leaks:
    fail("possible secrets in: " + ", ".join(leaks))
else:
    ok("no obvious keys in docs/config")

print()
print("RESULT:", "FAILED" if fails else "OK", f"({len(fails)} fail, {len(warns)} warn)")
sys.exit(1 if fails else 0)
