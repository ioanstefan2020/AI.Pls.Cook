#!/usr/bin/env python3
"""lib.py - the library holds skills and agents that are installed but INACTIVE, so they cost no tokens.

  python3 tools/lib.py list                 show active and library items
  python3 tools/lib.py enable  <name>...    activate (skill -> .agents/skills, agent -> .kit/agents-src, then gen)
  python3 tools/lib.py disable <name>...    deactivate; the item is kept in the library so it can be enabled again

A tool session discovers new skills and agents only when it starts, so restart it after enabling.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
LIB_SKILLS = ROOT / ".kit" / "library" / "skills"
LIB_AGENTS = ROOT / ".kit" / "library" / "agents-src"
SKILLS = ROOT / ".agents" / "skills"
AGENTS = ROOT / ".kit" / "agents-src"


def desc_of(path):
    m = re.search(r'^description:\s*(.+)$', path.read_text(), re.M)
    d = (m.group(1).strip().strip('"') if m else "")
    return (d[:90] + "...") if len(d) > 90 else d


def items():
    out = {}
    for d in sorted(LIB_SKILLS.glob("*/")) if LIB_SKILLS.exists() else []:
        out[("skill", d.name)] = {"lib": True, "active": (SKILLS / d.name / "SKILL.md").exists(), "path": d / "SKILL.md"}
    for f in sorted(LIB_AGENTS.glob("*.md")) if LIB_AGENTS.exists() else []:
        out[("agent", f.stem)] = {"lib": True, "active": (AGENTS / f.name).exists(), "path": f}
    for d in sorted(SKILLS.glob("*/")) if SKILLS.exists() else []:
        out.setdefault(("skill", d.name), {"lib": False, "active": True, "path": d / "SKILL.md"})
    for f in sorted(AGENTS.glob("*.md")) if AGENTS.exists() else []:
        out.setdefault(("agent", f.stem), {"lib": False, "active": True, "path": f})
    return out


def find(name, its):
    return [k for k in its if k[1] == name]


def regen():
    gen = ROOT / "tools" / "gen.py"
    r = subprocess.run([sys.executable, str(gen), str(ROOT)], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    return r.returncode


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("list", "enable", "disable"):
        print(__doc__)
        return 2
    its = items()
    if a[0] == "list":
        for kind in ("skill", "agent"):
            print(f"{kind}s:")
            for (k, n), v in sorted(its.items()):
                if k != kind:
                    continue
                state = "ACTIVE " if v["active"] else "library"
                print(f"  {state}  {n}  {desc_of(v['path'])}")
        return 0
    names = [x for x in a[1:] if not x.startswith("--")]
    if not names:
        print("name at least one item")
        return 2
    rc = 0
    changed_agents = False
    for n in names:
        keys = find(n, its)
        if not keys:
            print(f"{n}: not found")
            rc = 1
            continue
        for key in keys:
            kind, _ = key
            v = its[key]
            if a[0] == "enable":
                if v["active"]:
                    print(f"{kind} {n}: already active")
                    continue
                if kind == "skill":
                    shutil.copytree(LIB_SKILLS / n, SKILLS / n)
                    changed_agents = True  # agent files list preloaded skills: regenerate
                else:
                    shutil.copy(LIB_AGENTS / f"{n}.md", AGENTS / f"{n}.md")
                    changed_agents = True
                print(f"{kind} {n}: enabled")
            else:
                if not v["active"]:
                    print(f"{kind} {n}: already inactive")
                    continue
                # keep a copy in the library so nothing is lost and it can be enabled again
                if kind == "skill":
                    if not v["lib"]:
                        shutil.copytree(SKILLS / n, LIB_SKILLS / n)
                    shutil.rmtree(SKILLS / n)
                    changed_agents = True
                else:
                    if not v["lib"]:
                        LIB_AGENTS.mkdir(parents=True, exist_ok=True)
                        shutil.copy(AGENTS / f"{n}.md", LIB_AGENTS / f"{n}.md")
                    (AGENTS / f"{n}.md").unlink()
                    changed_agents = True
                print(f"{kind} {n}: disabled (kept in .kit/library)")
    if changed_agents:
        rc = rc or regen()
    print("Restart the tool session so it discovers the change. Then: python3 tools/check.py")
    return rc


if __name__ == "__main__":
    sys.exit(main())
