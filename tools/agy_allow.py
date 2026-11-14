#!/usr/bin/env python3
"""agy_allow.py - permission rules so an unattended agy agent does not stop at every command.

  python3 tools/agy_allow.py            print the rules (changes nothing)
  python3 tools/agy_allow.py --check    exit 0 when ~/.gemini/antigravity-cli/settings.json already allows them all
  python3 tools/agy_allow.py --apply    merge them into that file (a backup is written first); restart agy afterwards
  --host example.com                    also allow reading this host (repeatable); hosts found in docs/BRIEF.md are added
  --settings PATH                       use another settings file (default ~/.gemini/antigravity-cli/settings.json)

Why: agy asks before shell commands, file writes and network reads (toolPermission request-review). In an unattended
hackathon run that question is a stop. Rules in permissions.allow skip the question; permissions.deny always wins.
UNVERIFIED: the rule syntax comes from Google's Antigravity CLI docs (Nov 2026) and was not run on agy 1.5.3 here. After
--apply, open agy and run /permissions: the rules must be listed. If not, answer "always allow" at the first prompts instead.
Run it on EVERY machine. Broad on purpose (python3, git, package managers): a hackathon laptop, not a shared server.
"""
import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path.cwd()
DEFAULT_SETTINGS = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
BASE_CMDS = ["git", "python3", "python", "pip", "pip3", "ls", "cat", "head", "tail", "wc", "grep", "find", "sed", "awk", "sort", "diff",
             "mkdir", "touch", "cp", "mv", "echo", "pwd", "cd", "test", "which", "env", "curl", "node", "npm", "npx", "make", "bash", "sh"]
DENY = ["command(sudo)", "command(rm -rf /)", "command(rm -rf ~)", "command(git push --force)", "command(git push -f)",
        "command(git reset --hard origin)", "command(git clean -fdx)", "command(chmod -R 777)", "command(dd)", "command(mkfs)"]
HOSTS = ["registry.npmjs.org", "pypi.org", "files.pythonhosted.org", "github.com", "raw.githubusercontent.com", "api.github.com"]


def load(p):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return {}


def project_commands():
    out = set()
    kit = load(ROOT / "kit.json")
    for v in (kit.get("commands") or {}).values():
        out.add(v)
    for v in ((kit.get("smoke") or {}).get(k, "") for k in ("prepare", "cmd", "stop")):
        out.add(v)
    try:
        for line in (ROOT / "AGENTS.md").read_text().splitlines():
            m = re.match(r"^(build|test|run|lint):\s*(.+)$", line.strip())
            if m:
                out.add(m.group(2))
    except OSError:
        pass
    firsts = set()
    for c in out:
        for part in re.split(r"&&|;|\|\|", c or ""):
            w = part.strip().split()
            while w and re.match(r"^[A-Za-z_]+=", w[0]):
                w = w[1:]
            if w and re.match(r"^[\w./+-]+$", w[0]):
                firsts.add(w[0])
    return sorted(firsts)


def brief_hosts():
    try:
        t = (ROOT / "docs" / "BRIEF.md").read_text()
    except OSError:
        return []
    return sorted(set(re.findall(r"https?://([A-Za-z0-9.-]+\.[A-Za-z]{2,})", t)))


def top_dirs():
    skip = {".git", "node_modules", "__pycache__", ".venv"}
    return sorted(p.name for p in ROOT.iterdir() if p.is_dir() and p.name not in skip)


def rules(extra_hosts):
    allow = [f"command({c})" for c in sorted(set(BASE_CMDS + project_commands()))]
    allow.append("write_file(.)")
    allow += [f"write_file({d}/)" for d in top_dirs() if not d.startswith(".")]
    for h in sorted(set(HOSTS + brief_hosts() + list(extra_hosts))):
        allow.append(f"read_url({h})")
    return allow, list(DENY)


def main():
    ap = argparse.ArgumentParser(description="permission rules for unattended agy")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--host", action="append", default=[])
    ap.add_argument("--settings")
    a = ap.parse_args()
    path = Path(a.settings) if a.settings else DEFAULT_SETTINGS
    allow, deny = rules(a.host)
    cur = load(path) if path.exists() else {}
    perm = cur.get("permissions") or {}
    have_a, have_d = set(perm.get("allow") or []), set(perm.get("deny") or [])
    miss_a = [r for r in allow if r not in have_a]
    miss_d = [r for r in deny if r not in have_d]
    if a.check:
        if not miss_a and not miss_d:
            print(f"ok: {path} allows all {len(allow)} rules")
            return 0
        print(f"missing {len(miss_a)} allow and {len(miss_d)} deny rules in {path}: run python3 tools/agy_allow.py --apply and restart agy")
        return 1
    if not a.apply:
        print(f"# add to {path} under permissions (kit: python3 tools/agy_allow.py --apply does it, with a backup)")
        print(json.dumps({"permissions": {"allow": allow, "deny": deny}}, indent=2))
        print(f"# already present: {len(allow) - len(miss_a)} allow, {len(deny) - len(miss_d)} deny")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        bak = path.with_name(path.name + ".kit-bak-" + time.strftime("%Y%m%d-%H%M%S"))
        shutil.copy(path, bak)
        print(f"backup: {bak}")
    perm["allow"] = list(perm.get("allow") or []) + miss_a
    perm["deny"] = list(perm.get("deny") or []) + miss_d
    cur["permissions"] = perm
    path.write_text(json.dumps(cur, indent=2) + "\n")
    print(f"applied: +{len(miss_a)} allow, +{len(miss_d)} deny in {path}. Restart agy, run /permissions to confirm the rules are listed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
