#!/usr/bin/env python3
"""team.py - teamwork over plain git (GitHub or any remote). No server, no extra service.

Shared state lives in git itself:
  .kit/team.json          (committed) members, the paths each one owns, shared paths, integration owner
  .kit/me                 (local, gitignored) who YOU are on this machine
  refs/claims/<task-id>   a lock per task, created with a push that fails if it already exists (atomic)
  task/<id>-<name>        one branch per claimed task

  python3 tools/team.py init --integration ana --member ana:'src/api/**' --member bo:'src/ui/**' --shared 'docs/**' --shared README.md
  python3 tools/team.py me ana                    this machine is Ana
  python3 tools/team.py status                    claims, backlog tasks nobody has, branches, files two branches both touch
  python3 tools/team.py claim M1-03 [--worktree]  take a task (fails if someone has it) and create task/M1-03-ana
  python3 tools/team.py check-owned               files on this branch outside your paths (exit 1 if any)
  python3 tools/team.py sync                      fetch, rebase this branch on origin/main, preview conflicts first
  python3 tools/team.py push [--pr]               check-owned, tests from kit.json, push the branch (and open a PR with gh)
  python3 tools/team.py land M1-03                integration owner only: merge --no-ff into main, run tests, push, release the claim
  python3 tools/team.py release M1-03 [--force]   give a task back
  python3 tools/team.py start-prompt bo           the prompt to paste into bo's agent session

TRUNK MODE (hackathons, "mode": "trunk" in team.json): everybody works on main, paths are disjoint, tasks are pre-assigned in
.kit/tasks.json, every commit is shipped to the remote automatically and the agents talk through docs/comms/<person>.jsonl.
  python3 tools/team.py init --people 3                 people p1..p3 (then: assign p1 'src/api/**,tests/api/**')
  python3 tools/team.py assign p2 'src/ui/**,tests/ui/**'
  python3 tools/team.py plan-check                      is the plan sound: owners, deps, cycles, overlaps, load, critical path
  python3 tools/team.py me p2                           this machine is p2
  python3 tools/team.py hook install                    ship after every commit (post-commit hook)
  python3 tools/team.py ship                            fetch, rebase, owned-path check, push (exit 3 unfinished, 4 violation, 5 conflict, 6 network)
  python3 tools/team.py pull                            fetch and rebase only
  python3 tools/team.py next                            my ready tasks (and what to read first), or who blocks me (exit 2), or all done (exit 3)
  python3 tools/team.py start T-04                      refuses when a dependency is not done; tells the others
  python3 tools/team.py done T-04 [--note ..]           pushes the work, then tells everybody what it unlocks
  python3 tools/team.py say [--to p3] [--type question|blocked|handoff|info] "text"
  python3 tools/team.py inbox [--peek]                  new messages for me
  python3 tools/team.py board                           who is at which stage
  python3 tools/team.py wait [--for T-02] [--timeout 300]   poll until something I wait for happened (exit 2 on timeout)

HACKATHON EXTRAS (several agents per human, helper roles, questions, night shift):
  python3 tools/team.py set p5 --role verifier --human ioan     role (builder verifier integrator unblocker reviewer), human, port; a helper role gets default folders
  python3 tools/team.py set p7 --new --role reviewer --human ioan   add an agent later (then tasks for it in .kit/tasks.json, plan-check, commit)
  python3 tools/team.py clone-as p5 [--dir D]                   a second clone on this machine as p5: identity, hook, port
  python3 tools/team.py port [--env]                            this agent's dev-server port (base_port 3000 + its number)
  python3 tools/team.py ask "text" [--options "a|b"] [--rec a]  a question for the humans: recorded, shown on the board, seen by tools/alert.py
  python3 tools/team.py answer p3 "text" [--q p3-007]           a human answers (any clone); the agent reads it in its inbox
  python3 tools/team.py questions [--mine] [--json]             open questions
  python3 tools/team.py night on|off [--until ISO]              night shift: agents never wait for humans; questions queue
  python3 tools/team.py morning [--write]                       what happened: progress, open questions, assumptions, silent agents

MODES AND THE LOOP (v2.0; every agent tool):
  python3 tools/team.py mode                                    show this agent's mode: interactive (default) or continuous
  python3 tools/team.py mode continuous [--until ISO] [--all]   questions are QUEUED (team.py ask), never asked in chat; go on until finished or stuck
  python3 tools/team.py mode interactive [--all]                back to normal: prints the queued questions to ask the human now
  python3 tools/team.py loop on|off|status                      the build loop flag the Claude Code Stop hook obeys (team-build turns it on)
  python3 tools/team.py can-stop [--json] < last_message        may the agent end its turn now? exit 0 yes, 1 no (+ what to do)
  python3 tools/team.py preflight [--tool claude]               before the event: python, git identity, remote, push access, hook, clock, tool permissions
  python3 tools/team.py set p2 --tool claude                    which agent tool runs p2 (agy, claude, opencode, codex, zed, other)

Never force-pushes. Stops and tells you when git cannot decide. Tested with a local bare remote; GitHub accepts custom refs
under refs/claims/ like any other ref (not tested against GitHub here).
"""
import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("KIT_ROOT") or Path.cwd()).resolve()
TEAM = ROOT / ".kit" / "team.json"
ME = ROOT / ".kit" / "me"
CLAIMS = "refs/claims"


def git(*args, check=True, cwd=None, env=None):
    p = subprocess.run(["git", *args], cwd=cwd or ROOT, capture_output=True, text=True, env=env)
    if check and p.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{(p.stderr or p.stdout).strip()}")
    return p


def out(*args, **kw):
    return git(*args, **kw).stdout.strip()


def load():
    if not TEAM.exists():
        sys.exit("no .kit/team.json: run  python3 tools/team.py init --member name:'paths' ...")
    return json.loads(TEAM.read_text())


def me(required=True):
    n = ME.read_text().strip() if ME.exists() else ""
    if required and not n:
        sys.exit("who are you? run  python3 tools/team.py me <name>")
    return n


def remote(t):
    return t.get("remote", "origin")


def main_branch(t):
    return t.get("main", "main")


def match(path, globs):
    for g in globs:
        g = g.rstrip("/")
        if fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path, g + "/*") or (g.endswith("/**") and path.startswith(g[:-3] + "/")):
            return True
    return False


def owner_of(t, path):
    for name, m in t["members"].items():
        if match(path, m.get("owns", [])):
            return name
    return None


def fetch(t):
    git("fetch", "--prune", remote(t), check=False)
    git("fetch", remote(t), f"+{CLAIMS}/*:{CLAIMS}/*", check=False)


def claims(t):
    res = {}
    for line in out("for-each-ref", "--format=%(refname)|%(contents:subject)|%(committerdate:iso8601)", CLAIMS, check=False).splitlines():
        ref, subj, when = (line.split("|") + ["", ""])[:3]
        m = re.match(r"claim (\S+) by (\S+)", subj)
        if m:
            res[ref.rsplit("/", 1)[-1]] = {"owner": m.group(2), "when": when}
    return res


def backlog_ids():
    p = ROOT / "docs" / "BACKLOG.md"
    ids = []
    if p.exists():
        for line in p.read_text().splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.startswith("|") and cells and re.fullmatch(r"[A-Za-z]+\d*-?\d+[A-Za-z0-9-]*", cells[0] or "") and cells[0].lower() != "id":
                ids.append(cells[0])
    return ids


def changed_files(ref, base):
    mb = out("merge-base", base, ref, check=False)
    if not mb:
        return set()
    return set(out("diff", "--name-only", mb, ref, check=False).splitlines())


TRUNK_SHARED = ["docs/**", "README.md", "kit.json", ".kit/**", ".gitattributes", ".gitignore",
                # the kit itself: any agent may log feedback, evolve a skill or add one (skill-forge) without being refused by ship
                "AGENTS.md", "CLAUDE.md", ".agents/**", ".opencode/**", ".claude/**", ".mcp.json", "opencode.json"]


def write_team_md(t):
    lines = ["# Team", "", f"Mode: **{t.get('mode', 'branch')}**. Integration owner: **{t['integration']}**"
             + (f". Demo owner: **{t['demo']}**" if t.get("demo") else ""), "", "| person | owns |", "|--|--|"]
    lines += [f"| {n} | {', '.join(m['owns']) or '(none yet)'} |" for n, m in t["members"].items()]
    lines += ["", f"Shared (anyone may edit, small and often): {', '.join(t['shared'])}", ""]
    if trunk(t):
        lines += ["Rules: everybody works on main inside their own paths. Every commit is shipped to the remote by a hook (`team.py ship`).",
                  "Tasks are fixed in `.kit/tasks.json`; start one with `team.py start`, finish with `team.py done` (that tells the others what it unlocks).",
                  "Talk through `team.py say` and read with `team.py inbox` (files in docs/comms/, one per person, never edited by anyone else).",
                  "Interfaces live in docs/CONTRACTS.md and change only by agreement. Dependency manifests (package.json, requirements.txt) belong to the person who owns the skeleton: ask them with `say`."]
    else:
        lines += ["Rules: claim a task before starting (`team.py claim`), stay inside your paths (`team.py check-owned`), "
                  "interfaces live in docs/CONTRACTS.md and change only by agreement, push small, `team.py sync` often."]
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "TEAM.md").write_text("\n".join(lines) + "\n")


def cmd_init(a):
    members = {}
    if a.people:
        if not 1 <= a.people <= 8:
            sys.exit("--people must be 1..8")
        members = {f"p{i}": {"owns": []} for i in range(1, a.people + 1)}
    for m in a.member or []:
        name, _, paths = m.partition(":")
        members[name] = {"owns": [p for p in paths.split(",") if p]}
    if not members:
        sys.exit("give --people N or at least one --member name:'paths'")
    integ = a.integration or next(iter(members))
    if integ not in members:
        sys.exit("--integration must be one of the members")
    mode = a.mode or ("trunk" if a.people else "branch")
    shared = a.shared or (TRUNK_SHARED if mode == "trunk" else ["docs/**", "README.md", "kit.json", ".kit/**", ".gitattributes"])
    t = {"mode": mode, "members": members, "shared": shared, "integration": integ, "remote": "origin", "main": a.main}
    if mode == "trunk":
        t["demo"] = a.demo or integ
    TEAM.parent.mkdir(parents=True, exist_ok=True)
    TEAM.write_text(json.dumps(t, indent=2) + "\n")
    write_team_md(t)
    if mode == "trunk":
        COMMS.mkdir(parents=True, exist_ok=True)
        (COMMS / ".gitkeep").write_text("")
    print(f"wrote .kit/team.json ({mode} mode) and docs/TEAM.md for {', '.join(members)}. "
          + ("Next: assign paths (team.py assign), write .kit/tasks.json, team.py plan-check, commit, push; everyone then runs: team.py me <pK>" if mode == "trunk"
             else "Commit and push them, then everyone runs: team.py me <name>"))


def cmd_me(a):
    t = load()
    if not a.name:
        print(me())
        return
    if a.name not in t["members"]:
        sys.exit(f"{a.name} is not in .kit/team.json (members: {', '.join(t['members'])})")
    ME.write_text(a.name + "\n")
    print(f"this machine is {a.name}" + describe(t, a.name))


def cmd_claim(a):
    t, who = load(), me()
    fetch(t)
    held = claims(t)
    if a.task in held:
        sys.exit(f"{a.task} is already claimed by {held[a.task]['owner']} since {held[a.task]['when']}. Pick another task (team.py status).")
    tree = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git's built-in empty tree: a claim carries no files
    env = dict(os.environ, GIT_AUTHOR_NAME=who, GIT_AUTHOR_EMAIL=f"{who}@team", GIT_COMMITTER_NAME=who, GIT_COMMITTER_EMAIL=f"{who}@team")
    sha = subprocess.run(["git", "commit-tree", tree, "-m", f"claim {a.task} by {who}"], cwd=ROOT, capture_output=True, text=True, env=env).stdout.strip()
    p = git("push", remote(t), f"{sha}:{CLAIMS}/{a.task}", check=False)  # rejected if the ref exists: the lock
    if p.returncode != 0:
        fetch(t)
        h = claims(t).get(a.task)
        if h:
            sys.exit(f"{a.task} was just claimed by {h['owner']}. Pick another task.")
        sys.exit(f"could not push the claim:\n{p.stderr.strip()}")
    git("update-ref", f"{CLAIMS}/{a.task}", sha)
    branch = f"task/{a.task}-{who}"
    base = f"{remote(t)}/{main_branch(t)}"
    if a.worktree:
        wt = ROOT.parent / f"{ROOT.name}-{a.task}"
        git("worktree", "add", "-b", branch, str(wt), base)
        print(f"claimed {a.task}. Worktree: {wt}  (branch {branch}). Open your agent in that folder.")
    else:
        git("switch", "-c", branch, base)
        print(f"claimed {a.task}. On branch {branch}. Work only inside your paths; commit small; team.py sync / push.")


def cmd_release(a):
    t, who = load(), me()
    fetch(t)
    h = claims(t).get(a.task)
    if not h:
        print(f"{a.task} is not claimed")
        return
    if h["owner"] != who and not a.force:
        sys.exit(f"{a.task} belongs to {h['owner']}. Use --force only after you agreed it with them.")
    git("push", remote(t), f":{CLAIMS}/{a.task}", check=False)
    git("update-ref", "-d", f"{CLAIMS}/{a.task}", check=False)
    print(f"released {a.task}")


def cmd_status(a):
    t = load()
    if trunk(t):
        return cmd_board(a)
    fetch(t)
    base = f"{remote(t)}/{main_branch(t)}"
    held = claims(t)
    print(f"{'task':10}{'owner':10}{'branch state vs ' + base}")
    branches = {}
    for line in out("for-each-ref", "--format=%(refname:short)", f"refs/remotes/{remote(t)}/task/", check=False).splitlines():
        branches[line.split("/", 1)[1]] = line
    for task, h in sorted(held.items()):
        b = next((k for k in branches if k.startswith(f"task/{task}-")), None)
        st = "no branch pushed yet"
        if b:
            ahead_behind = out("rev-list", "--left-right", "--count", f"{base}...{branches[b]}", check=False).split()
            st = f"{b}: {ahead_behind[1] if len(ahead_behind) == 2 else '?'} ahead, {ahead_behind[0] if ahead_behind else '?'} behind"
        print(f"{task:10}{h['owner']:10}{st}")
    landed = {m.group(1) for s in out("log", "--format=%s", base, check=False).splitlines() if (m := re.fullmatch(r"merge (\S+)", s))}
    free = [i for i in backlog_ids() if i not in held and i not in landed]
    if landed:
        print(f"landed on {main_branch(t)}: {', '.join(sorted(landed))}")
    print(f"unclaimed in docs/BACKLOG.md: {', '.join(free) if free else 'none'}")
    mine = out("rev-parse", "--abbrev-ref", "HEAD", check=False)
    mine_files = changed_files("HEAD", base)
    over = []
    for k, ref in branches.items():
        if k == mine:
            continue
        both = mine_files & changed_files(ref, base)
        if both:
            over.append(f"  {k} and {mine} both change: {', '.join(sorted(both)[:6])}")
    print("overlaps (talk before you both go further):" if over else "no file overlaps with other task branches")
    print("\n".join(over))


def cmd_check_owned(_a):
    t, who = load(), me()
    base = f"{remote(t)}/{main_branch(t)}"
    mine = t["members"][who].get("owns", [])
    bad = []
    for f in sorted(changed_files("HEAD", base) | set(out("diff", "--name-only", check=False).splitlines())):
        if match(f, mine) or match(f, t.get("shared", [])):
            continue
        bad.append((f, owner_of(t, f)))
    if bad:
        print(f"{len(bad)} files outside your paths ({', '.join(mine) or 'none'}):")
        for f, o in bad:
            print(f"  {f}  -> owned by {o or 'nobody (ask the team to assign it)'}")
        print("Ask the owner to change it (or agree it in chat and docs/CONTRACTS.md), then adjust .kit/team.json.")
        sys.exit(1)
    print("ok: every changed file is yours or shared")


def cmd_sync(a):
    t = load()
    fetch(t)
    base = f"{remote(t)}/{main_branch(t)}"
    if out("status", "--porcelain", check=False):
        sys.exit("working tree not clean: commit or stash first")
    if git("merge-tree", "--write-tree", base, "HEAD", check=False).returncode not in (0,):
        r = git("merge-tree", "--write-tree", "--name-only", base, "HEAD", check=False)
        print("a rebase onto " + base + " would conflict in:\n" + "\n".join("  " + l for l in r.stdout.splitlines()[1:] if l and not l.startswith("CONFLICT")))
        if not a.force:
            sys.exit("not rebasing. Resolve with the person who owns those files (git rebase " + base + " when ready).")
    p = git("rebase", base, check=False)
    if p.returncode != 0:
        git("rebase", "--abort", check=False)
        sys.exit("rebase stopped on a conflict and was aborted; nothing changed.\n" + p.stdout.strip()[-300:])
    print(f"rebased on {base}")


def cmd_push(a):
    t = load()
    br = out("rev-parse", "--abbrev-ref", "HEAD")
    if br == main_branch(t):
        sys.exit(f"you are on {br}: work on a task branch (team.py claim); only the integration owner lands on {br}")
    try:
        cmd_check_owned(a)
    except SystemExit as e:
        if e.code:
            raise
    kj = {}
    try:
        kj = json.loads((ROOT / "kit.json").read_text())
    except (OSError, ValueError):
        pass
    for name in ("lint", "test"):
        c = kj.get("commands", {}).get(name)
        if c and not a.skip_tests:
            print(f"{name}: {c}")
            if subprocess.run(c, shell=True, cwd=ROOT).returncode != 0:
                sys.exit(f"{name} failed: not pushing (fix it, or --skip-tests and say so in the PR)")
    git("push", "-u", remote(t), br)
    print(f"pushed {br}")
    if a.pr:
        if not shutil.which("gh"):
            sys.exit("gh is not installed: open the pull request on the web page of the repository")
        r = subprocess.run(["gh", "pr", "create", "--fill", "--base", main_branch(t)], cwd=ROOT)
        sys.exit(r.returncode)


def cmd_land(a):
    t, who = load(), me()
    if who != t["integration"]:
        sys.exit(f"only the integration owner ({t['integration']}) lands tasks")
    if out("status", "--porcelain", check=False):
        sys.exit("working tree not clean")
    fetch(t)
    b = next((l.split("/", 1)[1] for l in out("for-each-ref", "--format=%(refname:short)", f"refs/remotes/{remote(t)}/task/{a.task}-*").splitlines()), None)
    if not b:
        sys.exit(f"no pushed branch task/{a.task}-*: the owner has to push first")
    m = main_branch(t)
    git("switch", m)
    git("pull", "--ff-only", remote(t), m)
    p = git("merge", "--no-ff", "-m", f"merge {a.task}", f"{remote(t)}/{b}", check=False)
    if p.returncode != 0:
        git("merge", "--abort", check=False)
        sys.exit(f"merge conflict: aborted, {m} unchanged. The task owner runs  team.py sync  and pushes again.\n{p.stdout.strip()[-300:]}")
    try:
        kj = json.loads((ROOT / "kit.json").read_text())
    except (OSError, ValueError):
        kj = {}
    c = kj.get("commands", {}).get("test")
    if c and not a.skip_tests and subprocess.run(c, shell=True, cwd=ROOT).returncode != 0:
        git("reset", "--hard", f"{remote(t)}/{m}")
        sys.exit(f"tests fail after merging {b}: undone ({m} is back at {remote(t)}/{m}). Tell the owner.")
    git("push", remote(t), m)
    git("push", remote(t), f":{CLAIMS}/{a.task}", check=False)
    git("update-ref", "-d", f"{CLAIMS}/{a.task}", check=False)
    print(f"landed {a.task} ({b}) on {m}, claim released")


def cmd_start_prompt(a):
    t = load()
    if a.name not in t["members"]:
        sys.exit(f"unknown member {a.name}")
    owns = ", ".join(t["members"][a.name]["owns"]) or "(ask the team)"
    if trunk(t):
        print(f"""You are {a.name}'s agent on a team project. Use the skill team-build. Read AGENTS.md, docs/TEAM.md, docs/PLAN-SPLIT.md, docs/CONTRACTS.md.
First: python3 tools/team.py me {a.name}; python3 tools/team.py hook install; python3 tools/team.py pull; python3 tools/team.py inbox; python3 tools/team.py next
Your paths: {owns}. Then work through your tasks without waiting for the human. Ask only the questions the skill allows.""")
        return
    print(f"""You are {a.name}'s agent on a team project. Read AGENTS.md, docs/TEAM.md, docs/CONTRACTS.md, docs/PLAN.md, docs/BACKLOG.md.
First run: python3 tools/team.py me {a.name}; python3 tools/team.py status
Your paths: {owns}. Shared: {', '.join(t['shared'])}. Edit nothing else; if you need a change elsewhere, tell {a.name} to ask the owner.
Loop per task: team.py claim <id> --worktree (or without it), implement with tests, commit small, team.py sync, team.py push --pr.
Run python3 tools/team.py status before starting a task and after every push. If it shows an overlap, stop and tell {a.name}.
Do not merge to {main_branch(t)}; {t['integration']} lands tasks with team.py land. Never force-push.""")


# ---------------------------------------------------------------- trunk mode (hackathons)
SIZE = {"XS": 1, "S": 2, "M": 4, "L": 8}
TASKS = ROOT / ".kit" / "tasks.json"
COMMS = ROOT / "docs" / "comms"
MARKS = ROOT / ".kit" / "read-marks.json"
SHIPLOG = ROOT / ".kit" / "ship.log"
LOCK = ROOT / ".kit" / "ship.lock"
HOOK_MARK = "# kit-team-hook"
AUTO_MERGE = {"docs/requirements.json", "docs/REQUIREMENTS.md"}
EX_UNFINISHED, EX_VIOLATION, EX_CONFLICT, EX_NET, EX_BUSY = 3, 4, 5, 6, 7
MODEF = ROOT / ".kit" / "mode.json"      # local: this agent's mode (gitignored)
LOOPF = ROOT / ".kit" / "loop"           # local: the build loop is on (gitignored)
STOPST = ROOT / ".kit" / "stop-hook.json"
MODES = ("interactive", "continuous")
TOOLS = ("agy", "claude", "opencode", "codex", "zed", "other")


def trunk(t):
    return t.get("mode") == "trunk"


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slog(msg):
    try:
        SHIPLOG.parent.mkdir(parents=True, exist_ok=True)
        with open(SHIPLOG, "a") as f:
            f.write(f"{now_iso()} {msg}\n")
    except OSError:
        pass


def ident_env(who, **extra):
    env = dict(os.environ, **extra)
    if not out("config", "user.name", check=False):
        env.update(GIT_AUTHOR_NAME=who, GIT_AUTHOR_EMAIL=f"{who}@team", GIT_COMMITTER_NAME=who, GIT_COMMITTER_EMAIL=f"{who}@team")
    return env


def lit(p):
    """the literal directory prefix of a path pattern: 'src/api/**' -> 'src/api'"""
    cut = len(p)
    for ch in "*?[":
        if ch in p:
            cut = min(cut, p.index(ch))
    return p[:cut].rstrip("/")


def overlap(a, b):
    la, lb = lit(a), lit(b)
    return la == lb or la.startswith(lb + "/") or lb.startswith(la + "/") or la == "" or lb == ""


def load_tasks():
    if not TASKS.exists():
        sys.exit("no .kit/tasks.json: the plan has no tasks yet (skill team-plan writes it)")
    d = json.loads(TASKS.read_text())
    ts = d["tasks"] if isinstance(d, dict) else d
    for x in ts:
        x.setdefault("deps", [])
        x.setdefault("paths", [])
        x.setdefault("size", "S")
        x.setdefault("req", [])
        x.setdefault("wave", 0)
        x.setdefault("priority", "must")
    return ts


def read_msgs():
    res = []
    for f in sorted(COMMS.glob("*.jsonl")) if COMMS.exists() else []:
        for i, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            try:
                m = json.loads(line)
            except ValueError:
                continue
            m["_file"], m["_n"] = f.name, i
            res.append(m)
    res.sort(key=lambda m: (m.get("ts", ""), m["_file"], m["_n"]))
    return res


def states(tasks, msgs):
    done = {m["task"] for m in msgs if m.get("type") == "done" and m.get("task")}
    done |= {x["id"] for x in tasks if x.get("priority") == "cut"}  # a cut task no longer blocks anybody: the contract and the mock stand in
    started = {}
    for m in msgs:
        if m.get("type") == "start" and m.get("task"):
            started[m["task"]] = m["from"]
    st = {}
    for x in tasks:
        if x.get("priority") == "cut":
            st[x["id"]] = "cut"
        elif x["id"] in done:
            st[x["id"]] = "done"
        elif all(d in done for d in x["deps"]):
            st[x["id"]] = "working" if x["id"] in started else "ready"
        else:
            st[x["id"]] = "blocked"
    return st


def git_dir_has(name):
    return (ROOT / out("rev-parse", "--git-path", name)).exists()


def conflicted():
    return out("diff", "--name-only", "--diff-filter=U", check=False).splitlines()


def resolve_ledger():
    """docs/requirements.json conflicted during a rebase: merge by requirement id (union, newest history wins)."""
    f = "docs/requirements.json"
    up, mine = git("show", f":2:{f}", check=False), git("show", f":3:{f}", check=False)
    a = json.loads(up.stdout) if up.returncode == 0 and up.stdout.strip() else {"version": 1, "requirements": []}
    b = json.loads(mine.stdout) if mine.returncode == 0 and mine.stdout.strip() else {"version": 1, "requirements": []}
    last = lambda r: (r.get("history") or [{"ts": ""}])[-1].get("ts", "")
    byid = {r["id"]: r for r in a["requirements"]}
    order = [r["id"] for r in a["requirements"]]
    for r in b["requirements"]:
        o = byid.get(r["id"])
        if o is None:
            order.append(r["id"])
        if o is None or last(r) >= last(o):
            byid[r["id"]] = r
    a["requirements"] = [byid[i] for i in order]
    (ROOT / f).write_text(json.dumps(a, indent=2, ensure_ascii=False) + "\n")
    git("add", f)


def rebase_onto(up):
    """Rebase on `up`. Returns the list of files that could not be merged ([] = fine; the rebase is aborted otherwise)."""
    env = dict(os.environ, KIT_NO_HOOK="1", GIT_EDITOR="true")
    p = git("rebase", "--autostash", up, check=False, env=env)
    for _ in range(30):
        if p.returncode == 0:
            return []
        bad = conflicted()
        if not bad or not all(b in AUTO_MERGE for b in bad):
            git("rebase", "--abort", check=False, env=env)
            return bad or ["(rebase failed: " + (p.stderr or p.stdout).strip()[-200:] + ")"]
        if "docs/requirements.json" in bad:
            resolve_ledger()
        if (ROOT / "tools" / "ledger.py").exists():
            subprocess.run([sys.executable, "tools/ledger.py", "render"], cwd=ROOT, capture_output=True)
            if (ROOT / "docs" / "REQUIREMENTS.md").exists():
                git("add", "docs/REQUIREMENTS.md", check=False)
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            p = git("rebase", "--skip", check=False, env=env)
        else:
            p = git("rebase", "--continue", check=False, env=env)
    git("rebase", "--abort", check=False, env=env)
    return ["(too many conflicts in a row)"]


def violations(t, who, up):
    mine = t["members"][who].get("owns", [])
    bad = []
    for f in sorted(changed_files("HEAD", up)):
        if not (match(f, mine) or match(f, t.get("shared", []))):
            bad.append((f, owner_of(t, f)))
    return bad


def acquire():
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    try:
        if LOCK.exists() and time.time() - LOCK.stat().st_mtime > 180:
            LOCK.unlink()
        os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except FileExistsError:
        return False


def do_ship(t, quiet=False):
    who = me()
    if who not in t["members"]:
        sys.exit(f"{who} is not in .kit/team.json")

    def say_(m):
        slog(m)
        if not quiet:
            print(m)
    if git_dir_has("rebase-merge") or git_dir_has("rebase-apply") or git_dir_has("MERGE_HEAD"):
        say_("ship: a rebase or merge is unfinished in this folder. Finish or abort it (git rebase --abort), then run ship again.")
        return EX_UNFINISHED
    if not out("remote", check=False):
        say_("ship: no git remote. Run: git remote add origin <url>  and  git push -u origin main")
        return EX_NET
    if not acquire():
        return EX_BUSY
    try:
        br = out("rev-parse", "--abbrev-ref", "HEAD")
        up = f"{remote(t)}/{br}"
        if git("fetch", remote(t), check=False).returncode != 0:
            say_("ship: cannot reach the remote (network or login). Your commits are safe locally; run ship again later.")
            return EX_NET
        if git("rev-parse", "--verify", "-q", up, check=False).returncode != 0:
            p = git("push", "-u", remote(t), br, check=False)
            say_(f"ship: first push of {br}" if p.returncode == 0 else "ship: push failed: " + p.stderr.strip()[-300:])
            return 0 if p.returncode == 0 else EX_NET
        bad = violations(t, who, up)
        if bad:
            say_(f"ship: NOT pushed. {len(bad)} changed file(s) are outside {who}'s paths ({', '.join(t['members'][who]['owns']) or 'none'}):")
            for f, o in bad:
                say_(f"  {f} -> owned by {o or 'nobody'}")
            say_(f"Undo that change (git revert <commit>) or ask the owner: team.py say --to {bad[0][1] or 'p1'} --type question \"...\". Nothing else is blocked once the net change is gone.")
            return EX_VIOLATION
        for attempt in range(4):
            behind = int(out("rev-list", "--count", f"HEAD..{up}", check=False) or 0)
            if behind:
                bad = rebase_onto(up)
                if bad:
                    say_("ship: NOT pushed. Merging origin/" + br + " conflicts in: " + ", ".join(bad) +
                         ". Rebase was aborted, nothing is lost. Ask the owner of those files (team.py say) or resolve them by hand, then run ship.")
                    return EX_CONFLICT
            ahead = int(out("rev-list", "--count", f"{up}..HEAD", check=False) or 0)
            if not ahead:
                say_("ship: up to date")
                return 0
            p = git("push", remote(t), f"HEAD:{br}", check=False)
            if p.returncode == 0:
                say_(f"ship: pushed {ahead} commit(s) to {up}")
                return 0
            err = (p.stderr or "")
            if not re.search(r"rejected|fetch first|non-fast-forward|stale info", err):
                say_("ship: push failed: " + err.strip()[-300:])
                return EX_NET
            git("fetch", remote(t), check=False)  # somebody pushed meanwhile: rebase again and retry
        say_("ship: someone keeps pushing at the same moment; run ship again.")
        return EX_NET
    finally:
        try:
            LOCK.unlink()
        except OSError:
            pass


def ship_blocking(t, wait=60):
    end = time.time() + wait
    while True:
        rc = do_ship(t, quiet=True)
        if rc != EX_BUSY or time.time() > end:
            return rc
        time.sleep(2)


def do_pull(t):
    if not out("remote", check=False):
        return []
    br = out("rev-parse", "--abbrev-ref", "HEAD")
    up = f"{remote(t)}/{br}"
    if git("fetch", remote(t), check=False).returncode != 0 or git("rev-parse", "--verify", "-q", up, check=False).returncode != 0:
        return []
    if int(out("rev-list", "--count", f"HEAD..{up}", check=False) or 0) == 0:
        return []
    return rebase_onto(up)


def cmd_ship(a):
    rc = do_ship(load(), a.quiet)
    sys.exit(0 if (rc == EX_BUSY and a.quiet) else rc)


def cmd_pull(_a):
    t = load()
    bad = do_pull(t)
    if bad:
        sys.exit("pull: conflicts in " + ", ".join(bad) + " (rebase aborted, nothing lost). Commit or discard your edits there, or ask the owner.")
    print("pull: up to date with " + remote(t))


def cmd_hook(a):
    p = ROOT / out("rev-parse", "--git-path", "hooks/post-commit")
    orig = p.with_name("post-commit.orig")
    ours = f"""#!/bin/sh
{HOOK_MARK}: ship every commit to the remote. Remove: python3 tools/team.py hook remove.  Skip once: KIT_NO_HOOK=1 git commit ...
[ -n "$KIT_NO_HOOK" ] && exit 0
prev="$(dirname "$0")/post-commit.orig"
[ -x "$prev" ] && "$prev"
[ -f tools/team.py ] || exit 0
python3 tools/team.py ship --quiet || echo "kit: this commit is NOT on the remote yet (see .kit/ship.log). Run: python3 tools/team.py ship" >&2
exit 0
"""
    has = p.exists() and HOOK_MARK in p.read_text()
    if a.action == "status":
        print("post-commit ship hook: " + ("installed" if has else "not installed"))
    elif a.action == "install":
        if p.exists() and not has:
            p.replace(orig)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(ours)
        p.chmod(0o755)
        print(f"installed {p.relative_to(ROOT) if p.is_relative_to(ROOT) else p}: every commit is shipped (log: .kit/ship.log)")
    else:
        if has:
            p.unlink()
            if orig.exists():
                orig.replace(p)
        print("hook removed")


def append_msg(who, text, typ="info", to="all", task="", files=None, unlocks=None, frm=None, **extra):
    COMMS.mkdir(parents=True, exist_ok=True)
    f = COMMS / f"{who}.jsonl"
    n = len(f.read_text().splitlines()) if f.exists() else 0
    m = {"id": f"{who}-{n + 1:03d}", "ts": now_iso(), "from": frm or who, "to": to, "type": typ, "task": task,
         "files": files or [], "unlocks": unlocks or [], "text": text}
    m.update(extra)
    with open(f, "a") as fh:
        fh.write(json.dumps(m, ensure_ascii=False) + "\n")
    return m, f


def publish(t, who, m, f):
    rel = f.relative_to(ROOT).as_posix()
    env = ident_env(who, KIT_NO_HOOK="1")
    git("add", rel, env=env)
    git("commit", "-q", "-m", f"comms {who}: {m['type']} {m['task']}".strip(), "--", rel, env=env)
    return ship_blocking(t)


def cmd_say(a):
    t, who = load(), me()
    to = a.to or "all"
    m, f = append_msg(who, a.text, a.type, to, a.task or "", [x for x in (a.files or "").split(",") if x])
    rc = publish(t, who, m, f)
    print(f"{m['id']} -> {to}: {a.text}" + ("" if rc == 0 else f"   (saved locally, not on the remote yet: ship exit {rc})"))
    sys.exit(0 if rc in (0, EX_NET) else rc)


def get_task(tasks, tid):
    x = next((x for x in tasks if x["id"] == tid), None)
    if not x:
        sys.exit(f"no task {tid} in .kit/tasks.json (ids: {', '.join(y['id'] for y in tasks)})")
    return x


def cmd_start(a):
    t, who = load(), me()
    do_pull(t)
    tasks = load_tasks()
    x = get_task(tasks, a.task)
    st = states(tasks, read_msgs())
    if x["owner"] != who and not a.force:
        sys.exit(f"{a.task} belongs to {x['owner']}, not {who}.")
    if st[a.task] == "blocked" and not a.force:
        miss = [d for d in x["deps"] if st.get(d) not in ("done", "cut")]
        who_ = ", ".join("%s (%s)" % (d, get_task(tasks, d)["owner"]) for d in miss)
        sys.exit(f"{a.task} is blocked: waiting for {who_}. Do another ready task (team.py next) or team.py wait --for {miss[0]}.")
    if st[a.task] == "done":
        sys.exit(f"{a.task} is already done")
    ck = clock_info()
    if ck and ck["phase"] != "build" and x["priority"] != "must" and not a.force:
        sys.exit(f"{a.task} is {x['priority']} and the clock says {ck['phase']}: not started. Skill scope-cut decides what to drop.")
    m, f = append_msg(who, f"starting {a.task}: {x.get('title', '')}", "start", "all", a.task)
    publish(t, who, m, f)
    print(f"started {a.task}. Paths: {', '.join(x['paths']) or '(see docs/PLAN-SPLIT.md)'}")


def cmd_done(a):
    t, who = load(), me()
    tasks = load_tasks()
    x = get_task(tasks, a.task)
    if x["owner"] != who and not a.force:
        sys.exit(f"{a.task} belongs to {x['owner']}, not {who}.")
    dirty = [l for l in out("status", "--porcelain", check=False).splitlines() if not re.match(r"..\s+(\.kit/|docs/comms/)", l)]
    if dirty:
        sys.exit("uncommitted changes would not be part of the announcement:\n  " + "\n  ".join(dirty[:8]) + "\nCommit them first (the hook ships it), then run done again.")
    rc = ship_blocking(t)
    if rc != 0:
        sys.exit(f"not announcing {a.task}: the work is not on the remote yet (ship exit {rc}). Fix that (team.py ship), then run done again.")
    unlocks = [y["id"] for y in tasks if a.task in y["deps"]]
    files = [f for f in out("ls-files", check=False).splitlines() if match(f, x["paths"])][:40] if not a.files else a.files.split(",")
    who_unlocked = sorted({y["owner"] for y in tasks if y["id"] in unlocks})
    text = a.note or f"{a.task} done: {x.get('title', '')}"
    if unlocks:
        text += ". Unlocks " + ", ".join("%s (%s)" % (u, get_task(tasks, u)["owner"]) for u in unlocks)
    m, f = append_msg(who, text, "done", ",".join(who_unlocked) or "all", a.task, files, unlocks)
    rc = publish(t, who, m, f)
    print(f"{a.task} done and announced" + (f"; unlocks {', '.join(unlocks)}" if unlocks else "") + ("" if rc == 0 else f" (message saved locally, ship exit {rc})"))
    nudge()


def fmt_msg(m):
    to = m.get("to", "all")
    s = f"[{m.get('ts', '')[5:16].replace('T', ' ')}] {m['from']} -> {to} ({m.get('type', 'info')}{' ' + m['task'] if m.get('task') else ''}): {m.get('text', '')}"
    if m.get("files"):
        s += "\n      files: " + ", ".join(m["files"][:12]) + (" ..." if len(m["files"]) > 12 else "")
    return s


def for_me(m, who):
    to = [x.strip() for x in str(m.get("to", "all")).split(",")]
    return m["from"] != who and ("all" in to or who in to)


def cmd_inbox(a):
    t, who = load(), me()
    if not a.no_pull:
        do_pull(t)
    marks = json.loads(MARKS.read_text()) if MARKS.exists() else {}
    msgs = read_msgs()
    new = [m for m in msgs if m["_n"] > marks.get(m["_file"], 0) and for_me(m, who)]
    for m in new:
        print(fmt_msg(m))
    if not new:
        print("no new messages")
    if not a.peek:
        for m in msgs:
            marks[m["_file"]] = max(marks.get(m["_file"], 0), m["_n"])
        MARKS.parent.mkdir(parents=True, exist_ok=True)
        MARKS.write_text(json.dumps(marks))


def cmd_board(_a):
    t = load()
    do_pull(t)
    tasks, msgs = load_tasks(), read_msgs()
    st = states(tasks, msgs)
    print(f"{'who':5}{'done':>6}  {'now':22}{'last message'}")
    for p in t["members"]:
        mine = [x for x in tasks if x["owner"] == p]
        d = sum(1 for x in mine if st[x["id"]] == "done")
        cur = [x["id"] for x in mine if st[x["id"]] == "working"] or ["ready:" + ",".join(x["id"] for x in mine if st[x["id"]] == "ready")[:14]] if any(st[x["id"]] in ("working", "ready") for x in mine) else ["-" if d == len(mine) else "blocked"]
        last = next((m for m in reversed(msgs) if m["from"] == p), None)
        print(f"{p:5}{f'{d}/{len(mine)}':>6}  {cur[0]:22}{(last['ts'][5:16].replace('T', ' ') + ' ' + last.get('text', '')[:60]) if last else '(silent)'}")
    tot = sum(1 for v in st.values() if v == "done")
    print(f"total {tot}/{len(tasks)} tasks done; blocked: {', '.join(k for k, v in st.items() if v == 'blocked') or 'none'}")
    ahead = [m for m in msgs if m.get("type") in ("blocked", "question")][-3:]
    for m in ahead:
        print("  open " + fmt_msg(m))
    if any(m.get("role") or m.get("human") for m in t["members"].values()):
        print("agents: " + "; ".join(p + describe(t, p) for p in t["members"]))
    for q in open_questions(msgs):
        print(f"  QUESTION for the humans from {q['from']} ({q['id']}): {q['text'][:90]}")
    modes = {}
    for m in msgs:
        if m.get("type") == "mode":
            modes[m["from"]] = m.get("text", "")
    if modes:
        print("modes: " + "; ".join(f"{k}: {v}" for k, v in modes.items()))
    nl = night_line(t)
    if nl:
        print(nl)


def clock_info():
    """Time left to the deadline in kit.json hackathon.deadline and the phase: build, freeze (no new features), demo (no code), over."""
    try:
        cfg = json.loads((ROOT / "kit.json").read_text()).get("hackathon", {})
    except (OSError, ValueError):
        cfg = {}
    dl = cfg.get("deadline")
    if not dl:
        return None
    try:
        end = datetime.fromisoformat(dl)
    except ValueError:
        return None
    if end.tzinfo is None:
        end = end.astimezone()
    left = (end - datetime.now(timezone.utc)).total_seconds() / 60
    fz, dm = int(cfg.get("freeze_before_min", 120)), int(cfg.get("demo_prep_min", 60))
    phase = "over" if left <= 0 else "demo" if left <= dm else "freeze" if left <= fz else "build"
    return {"left_min": left, "phase": phase, "freeze": fz, "demo": dm, "deadline": dl}


def clock_line(c):
    h, m = divmod(max(0, int(c["left_min"])), 60)
    note = {"build": "build: features allowed", "freeze": "FREEZE: no new features, only must tasks, fixes, README and demo script",
            "demo": "DEMO PREP: no code changes except a blocker; clean-clone test, rehearsal, fallback video", "over": "DEADLINE PASSED"}[c["phase"]]
    return f"CLOCK {h}h{m:02d} left (deadline {c['deadline']}): {note}"


def cmd_clock(a):
    if a.set:
        datetime.fromisoformat(a.set)  # validates
        kj = json.loads((ROOT / "kit.json").read_text())
        kj.setdefault("hackathon", {})["deadline"] = a.set
        if a.freeze_min:
            kj["hackathon"]["freeze_before_min"] = a.freeze_min
        (ROOT / "kit.json").write_text(json.dumps(kj, indent=2) + "\n")
    c = clock_info()
    print(clock_line(c) if c else "no deadline set: python3 tools/team.py clock --set 2026-11-14T14:00+02:00")


def cmd_finished(_a):
    tasks, msgs = load_tasks(), read_msgs()
    st = states(tasks, msgs)
    left = [k for k, v in st.items() if v not in ("done", "cut")]
    print("finished: every task is done or cut" if not left else f"not finished: {len(left)} task(s) left: {', '.join(left[:12])}")
    sys.exit(0 if not left else 1)


def cmd_prio(a):
    tasks = load_tasks()
    get_task(tasks, a.task)
    d = json.loads(TASKS.read_text())
    ts = d["tasks"] if isinstance(d, dict) else d
    for x in ts:
        if x["id"] == a.task:
            x["priority"] = a.level
    TASKS.write_text(json.dumps(d if isinstance(d, dict) else ts, indent=1) + "\n")
    t, who = load(), me()
    m, f = append_msg(who, f"{a.task} priority -> {a.level}" + (f": {a.why}" if a.why else ""), "info", "all", a.task)
    env = ident_env(who, KIT_NO_HOOK="1")
    git("add", ".kit/tasks.json", f.relative_to(ROOT).as_posix(), env=env)
    git("commit", "-q", "-m", f"plan: {a.task} -> {a.level}", env=env)
    rc = ship_blocking(t)
    print(f"{a.task} is now {a.level}" + ("" if rc == 0 else f" (saved locally, ship exit {rc})"))


def nudge():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import usage
        line = usage.nudge_line(str(ROOT))
        if line:
            print(line)
    except Exception:
        pass


def cmd_next(a):
    t, who = load(), me()
    if not a.no_pull:
        do_pull(t)
    tasks, msgs = load_tasks(), read_msgs()
    st = states(tasks, msgs)
    mine = sorted([x for x in tasks if x["owner"] == who], key=lambda x: (x["wave"], x["id"]))
    parked = q_parked(msgs, who)
    ready = [x for x in mine if st[x["id"]] in ("ready", "working") and x["id"] not in parked]
    open_ = [x for x in mine if st[x["id"]] not in ("done", "cut") and x["id"] not in parked]
    ck = clock_info()
    if ck and not a.json:
        print(clock_line(ck))
    if not a.json:
        print(mode_line(t))
        if effective_mode(t)[1].startswith("team-wide"):
            print(night_line(t))
        if parked:
            print("parked (waiting for a human answer to your question): " + ", ".join(f"{k} ({v})" for k, v in parked.items()))
    if ck and ck["phase"] in ("freeze", "demo", "over"):
        ready = [x for x in ready if x["priority"] == "must"] if ck["phase"] == "freeze" else []
        if ck["phase"] != "freeze":
            if not a.json:
                print("No task is offered now. Do the demo-prep list of skill freeze-and-ship (clean-clone test, README, demo script, fallback), fix blockers only.")
            sys.exit(4)
    if a.json:
        print(json.dumps({"ready": [x["id"] for x in ready], "blocked": [x["id"] for x in open_ if st[x["id"]] == "blocked"], "parked": sorted(parked)}))
    if not a.json:
        nudge()
    if ready:
        if not a.json:
            print(f"{who}: {len(ready)} task(s) ready, in this order:")
            for x in ready:
                print(f"  {x['id']} [{x['size']}] {x.get('title', '')}  paths: {', '.join(x['paths']) or '-'}  requirements: {', '.join(x['req']) or '-'}  ({st[x['id']]})")
                if x.get("skill"):
                    print(f"      load skill {x['skill']} first (it says how to do this kind of task)")
                for d in x["deps"]:
                    dm = next((m for m in reversed(msgs) if m.get("type") == "done" and m.get("task") == d), None)
                    if dm:
                        print(f"      read first (from {d}, {dm['from']}): {', '.join(dm.get('files', [])[:10]) or 'see docs/CONTRACTS.md'}")
        sys.exit(0)
    if parked and not open_:
        if not a.json:
            mode = effective_mode(t)[0]
            print(f"{who}: only tasks that wait for a human answer are left (" + ", ".join(parked) + "). " +
                  ("CONTINUOUS: do not ask in chat. Help others (cross-review, tests) and `team.py wait` for answers; when nothing workable is left, end with a summary that lists your queued questions (team.py questions --mine)."
                   if mode == "continuous" else "INTERACTIVE: end your turn now with the QUESTION: line(s) of those questions (team.py questions --mine)."))
        sys.exit(5)
    if open_ and not any(any(st.get(d) not in ("done", "cut") for d in x["deps"]) for x in open_):
        if not a.json:
            print(f"{who}: only should/nice tasks are left and the clock froze them out: {', '.join(x['id'] for x in open_)}. Nothing more to build; skill scope-cut, then the demo-prep list.")
        sys.exit(3)
    if open_:
        if not a.json:
            print(f"{who}: nothing ready. Blocked:")
            for x in open_:
                miss = [d for d in x["deps"] if st.get(d) not in ("done", "cut")]
                print(f"  {x['id']} {x.get('title', '')} <- waiting for " + ", ".join("%s (%s, %s)" % (d, get_task(tasks, d)["owner"], st[d]) for d in miss))
            print("Do other useful work inside your paths first (tests, mocks of the missing parts, docs). Then: python3 tools/team.py wait")
        sys.exit(2)
    if not a.json:
        print(f"{who}: all your tasks are done. Check team.py board; offer help with: team.py say --type info \"free, who needs a review or a test?\"")
    sys.exit(3)


def cmd_wait(a):
    t, who = load(), me()
    want = [x for x in (a.for_ or "").split(",") if x]
    marks = json.loads(MARKS.read_text()) if MARKS.exists() else {}
    end = time.time() + a.timeout
    while True:
        bad = do_pull(t)
        if bad:
            sys.exit("wait: pull conflicts in " + ", ".join(bad))
        tasks, msgs = load_tasks(), read_msgs()
        st = states(tasks, msgs)
        if want:
            if all(st.get(w) == "done" for w in want):
                print(f"{', '.join(want)} done. Run: team.py inbox ; team.py next")
                return
        else:
            ck = clock_info()
            ph = ck["phase"] if ck else "build"
            ready = [x["id"] for x in tasks if x["owner"] == who and st[x["id"]] in ("ready", "working")
                     and (ph == "build" or (ph == "freeze" and x["priority"] == "must"))]
            new = [m for m in msgs if m["_n"] > marks.get(m["_file"], 0) and for_me(m, who)]
            if ready or new:
                print(("ready now: " + ", ".join(ready) + ". " if ready else "") + (f"{len(new)} new message(s): run team.py inbox" if new else ""))
                return
        if time.time() >= end:
            print("wait: timeout, nothing changed. Ask the human or the blocking person (team.py board, team.py say).")
            sys.exit(2)
        time.sleep(a.interval)


def cmd_assign(a):
    t = load()
    if a.name not in t["members"]:
        sys.exit(f"{a.name} is not a member ({', '.join(t['members'])})")
    new = [p for p in a.paths.split(",") if p]
    t["members"][a.name]["owns"] = (t["members"][a.name].get("owns", []) + new) if a.add else new
    TEAM.write_text(json.dumps(t, indent=2) + "\n")
    write_team_md(t)
    print(f"{a.name} owns: {', '.join(t['members'][a.name]['owns'])}")


def cmd_plan_check(_a):
    t = load()
    errs, warns = [], []
    tasks = load_tasks()
    people = list(t["members"])
    ids = [x["id"] for x in tasks]
    if len(set(ids)) != len(ids):
        errs.append("duplicate task ids: " + ", ".join(sorted({i for i in ids if ids.count(i) > 1})))
    byid = {x["id"]: x for x in tasks}
    for x in tasks:
        if x.get("owner") not in people:
            errs.append(f"{x['id']}: owner {x.get('owner')!r} is not one of {', '.join(people)}")
        for d in x["deps"]:
            if d not in byid:
                errs.append(f"{x['id']}: depends on unknown task {d}")
        if x["priority"] not in ("must", "should", "nice", "cut"):
            errs.append(f"{x['id']}: priority {x['priority']!r} must be must, should, nice or cut")
        if x["size"] not in SIZE:
            errs.append(f"{x['id']}: size {x['size']!r} must be one of {', '.join(SIZE)}")
        own = t["members"].get(x.get("owner"), {}).get("owns", [])
        for p in x["paths"]:
            if not any(lit(p).startswith(lit(o)) for o in own) and not match(p, t.get("shared", [])) and not match(lit(p) + "/x", t.get("shared", [])):
                errs.append(f"{x['id']}: path {p} is outside {x.get('owner')}'s paths ({', '.join(own) or 'none'})")
    # cycles + critical path
    memo, visiting = {}, set()

    def cp(i):
        if i in memo:
            return memo[i]
        if i in visiting:
            raise RecursionError(i)
        visiting.add(i)
        x = byid[i]
        best = max([cp(d) for d in x["deps"] if d in byid] or [0])
        visiting.discard(i)
        memo[i] = best + SIZE.get(x["size"], 2)
        return memo[i]
    crit = 0
    try:
        crit = max([cp(i) for i in ids] or [0])
    except RecursionError as e:
        errs.append(f"dependency cycle through {e}")
    load_ = {p: sum(SIZE.get(x["size"], 2) for x in tasks if x.get("owner") == p) for p in people}
    for p in people:
        mine = [x for x in tasks if x.get("owner") == p]
        if not mine:
            errs.append(f"{p} has no tasks")
        elif not any(not x["deps"] for x in mine):
            errs.append(f"{p} has no task that can start at once (every task has a dependency): give {p} a first task with no deps (skeleton piece, mock, test, docs)")
        if not t["members"][p].get("owns"):
            errs.append(f"{p} owns no paths (team.py assign {p} 'dir/**')")
    ps = people
    for i, p in enumerate(ps):
        for q in ps[i + 1:]:
            for a_ in t["members"][p].get("owns", []):
                for b_ in t["members"][q].get("owns", []):
                    if overlap(a_, b_):
                        errs.append(f"{p} ({a_}) and {q} ({b_}) own overlapping paths")
    if load_ and min(load_.values()) and max(load_.values()) > 1.6 * min(load_.values()):
        warns.append("load is uneven: " + ", ".join(f"{p}={v}" for p, v in load_.items()) + " (aim for within 1.6x)")
    if t.get("demo") not in people:
        warns.append("no demo owner: set \"demo\" in .kit/team.json")
    humans = {}
    for p in people:
        m = t["members"][p]
        if m.get("role") and m["role"] not in ROLES:
            errs.append(f"{p}: role {m['role']!r} must be one of {', '.join(ROLES)}")
        if m.get("human"):
            humans.setdefault(m["human"], []).append(p)
    for h, ps_ in humans.items():
        if len(ps_) > 2:
            warns.append(f"human {h} guides {len(ps_)} agents ({', '.join(ps_)}): more than 2 is rarely worth it (attention and quota)")
    notool = [p for p in people if not t["members"][p].get("tool")]
    if notool and len(people) > 1:
        warns.append("agent tool not recorded for " + ", ".join(notool) + " (team.py set pK --tool agy|claude|opencode|codex): PLAN-SPLIT cannot give exact start commands")
    ports = [port_of(t, p) for p in people]
    if len(set(ports)) != len(ports):
        errs.append("two agents share a port: " + ", ".join(f"{p}={port_of(t, p)}" for p in people))
    for x in tasks:
        if x.get("skill") is not None and not isinstance(x["skill"], str):
            errs.append(f"{x['id']}: skill must be a skill name")
    led = ROOT / "docs" / "requirements.json"
    if led.exists():
        reqs = json.loads(led.read_text()).get("requirements", [])
        covered = {r for x in tasks for r in x["req"]}
        for r in reqs:
            if r["id"] in covered or any(tid in byid for tid in r.get("tasks", [])) or r.get("status") == "dropped":
                continue
            errs.append(f"requirement {r['id']} ({r['text'][:50]}) is in no task")
        known = {r["id"] for r in reqs}
        for x in tasks:
            for r in x["req"]:
                if known and r not in known:
                    warns.append(f"{x['id']}: unknown requirement {r}")
    else:
        warns.append("no docs/requirements.json: the ledger is empty, so coverage was not checked")
    bl = set(backlog_ids())
    if bl and bl != set(ids):
        warns.append("docs/BACKLOG.md ids differ from .kit/tasks.json: " + ", ".join(sorted(bl ^ set(ids))[:8]))
    print(f"{'who':5}{'tasks':>6}{'load':>6}   first tasks (no deps)")
    for p in people:
        mine = [x for x in tasks if x.get("owner") == p]
        print(f"{p:5}{len(mine):>6}{load_[p]:>6}   {', '.join(x['id'] for x in mine if not x['deps']) or '-'}")
    print(f"tasks {len(tasks)}, critical path {crit} size units (XS1 S2 M4 L8), total {sum(load_.values())}, ideal split {sum(load_.values()) / max(1, len(people)):.1f} each")
    for w in warns:
        print("WARN:", w)
    for e in errs:
        print("ERROR:", e)
    print("plan-check: " + ("FAILED" if errs else "OK"))
    sys.exit(1 if errs else 0)


# ---- agents per human, roles, ports, questions for the humans, night shift (hackathon profile) ----
ROLES = ["builder", "verifier", "integrator", "unblocker", "reviewer"]
ROLE_PATHS = {  # default folders of the helper roles (a helper never edits a builder's source files)
    "verifier": ["tests/e2e/**", "tests/demo/**", "docs/bugs/**"],
    "integrator": ["README.md", "demo/**", "docs/DEMO.md", "docs/PITCH.md"],
    "unblocker": ["mocks/**", "fixtures/**", "docs/research/api/**"],
    "reviewer": ["docs/reviews/**"],
}


def port_of(t, who):
    m = t["members"].get(who, {})
    if m.get("port"):
        return int(m["port"])
    mm = re.search(r"(\d+)$", who)
    return int(t.get("base_port", 3000)) + (int(mm.group(1)) if mm else 0)


def describe(t, who):
    m = t["members"].get(who, {})
    bits = [m.get("role"), ("human " + m["human"]) if m.get("human") else None, m.get("tool"), "port %d" % port_of(t, who)]
    return " (" + ", ".join(b for b in bits if b) + ")"


def save_team(t):
    TEAM.write_text(json.dumps(t, indent=2) + "\n")
    write_team_md(t)


def ship_files(t, who, files, msg):
    env = ident_env(who, KIT_NO_HOOK="1")
    git("add", *files, env=env)
    git("commit", "-q", "-m", msg, env=env)
    return ship_blocking(t)


def cmd_set(a):
    t = load()
    if a.name not in t["members"]:
        if a.new and re.fullmatch(r"p\d+", a.name):
            t["members"][a.name] = {"owns": []}
        else:
            sys.exit(f"{a.name} is not a member ({', '.join(t['members'])}); to add a new agent: team.py set pK --new --role R --human H")
    m = t["members"][a.name]
    if a.role:
        if a.role not in ROLES:
            sys.exit(f"role must be one of {', '.join(ROLES)}")
        m["role"] = a.role
        if not m.get("owns") and a.role in ROLE_PATHS:
            m["owns"] = list(ROLE_PATHS[a.role])
    if a.human:
        m["human"] = a.human
    if getattr(a, "tool", None):
        if a.tool not in TOOLS:
            sys.exit(f"tool must be one of {', '.join(TOOLS)}")
        m["tool"] = a.tool
    if a.port:
        m["port"] = a.port
    if a.base_port:
        t["base_port"] = a.base_port
    save_team(t)
    print(a.name + describe(t, a.name) + " owns: " + (", ".join(m.get("owns", [])) or "(nothing yet: team.py assign)"))


def cmd_port(a):
    t = load()
    who = a.name or me()
    port = port_of(t, who)
    if a.env:
        print(f"export PORT={port} KIT_PERSON={who}")
    else:
        print(port)


def cmd_clone(a):
    """A second agent on the same machine = a second clone with its own identity, hook and port."""
    t = load()
    if a.name not in t["members"]:
        sys.exit(f"{a.name} is not a member ({', '.join(t['members'])})")
    url = out("remote", "get-url", remote(t), check=False)
    if not url:
        sys.exit("this project has no remote: git remote add origin <url> and push first, then clone-as")
    dest = Path(a.dir) if a.dir else ROOT.parent / f"{ROOT.name}-{a.name}"
    if dest.exists():
        sys.exit(f"{dest} already exists")
    p = subprocess.run(["git", "clone", "-q", url, str(dest)], capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit("git clone failed:\n" + (p.stderr or p.stdout).strip())
    for k in ("user.name", "user.email"):
        v = out("config", k, check=False)
        if v:
            subprocess.run(["git", "config", k, v], cwd=dest)
    (dest / ".kit").mkdir(exist_ok=True)
    (dest / ".kit" / "me").write_text(a.name + "\n")
    r = subprocess.run([sys.executable, str(dest / "tools" / "team.py"), "hook", "install"], cwd=dest, capture_output=True, text=True,
                       env=dict(os.environ, KIT_ROOT=str(dest)))
    print(f"cloned to {dest} as {a.name}{describe(t, a.name)}")
    print("hook: " + ((r.stdout or r.stderr).strip().splitlines() or ["?"])[-1])
    for f in ("docs/USER.md", ".env"):
        if (ROOT / f).exists():
            print(f"note: {f} is local and was not copied: copy it if the agent needs it")
    print(f"next: cd {dest} && python3 tools/team.py preflight, start your agent there (agy: tools/agy_allow.py --apply once per machine; "
          "Claude Code: start `claude` once and accept the trust dialog), say team-build.")
    print(f"      dev servers in that clone use PORT={port_of(t, a.name)} (python3 tools/team.py port)")


def open_questions(msgs):
    """questions agents asked the humans that nobody answered yet. Order-independent for answers that name the question
    (two machines can write the same second, and the sort by timestamp then ties)."""
    qs = [m for m in msgs if m.get("type") == "human-question"]
    answers = [m for m in msgs if m.get("type") == "answer"]
    done = {m["re"] for m in answers if m.get("re")}
    qs = [q for q in qs if q["id"] not in done]
    for m in answers:
        if m.get("re"):
            continue
        cand = [q for q in qs if q["from"] == str(m.get("to", "")) and q.get("ts", "") <= m.get("ts", "")] or [q for q in qs if q["from"] == str(m.get("to", ""))]
        if cand:
            qs.remove(cand[0])
    return qs


def cmd_ask(a):
    t, who = load(), me()
    opts = [o.strip() for o in (a.options or "").split("|") if o.strip()]
    text = a.text + ((" Options: " + " / ".join(f"{chr(65 + i)}) {o}" for i, o in enumerate(opts))) if opts else "") + ((" Recommendation: " + a.rec) if a.rec else "")
    m, f = append_msg(who, text, "human-question", "human", a.task or "")
    rc = publish(t, who, m, f)
    mode = effective_mode(t)[0]
    rec = f"recorded as {m['id']}" + ("" if rc in (0, EX_NET) else f"; ship exit {rc}") + ("; task " + a.task + " is parked until the answer" if a.task else "; tip: pass --task T-xx so that task is parked and team.py next skips it")
    if mode == "continuous":
        print(f"QUEUED: {text}")
        print(f"({rec}. CONTINUOUS mode: do NOT ask this in chat and do not end your turn for it. Take the safe reversible default if one exists "
              "(python3 tools/note.py assume ...) or leave that task and go on with the others. It is asked when the human switches to interactive.)")
    else:
        print(f"QUESTION: {text}")
        print(f"({rec}; the humans see it on team.py board and through tools/alert.py. Do the other ready tasks first; when none is left end your turn with the QUESTION: line above)")


def cmd_answer(a):
    t, who = load(), me()
    do_pull(t)
    msgs = read_msgs()
    target = a.agent
    opens = [q for q in open_questions(msgs) if q["from"] == target]
    ref = a.q or (opens[-1]["id"] if opens else "")
    if not ref:
        print(f"note: {target} has no open question; the answer is sent anyway")
    m, f = append_msg(who, a.text, "answer", target, "", frm="human", re=ref)
    rc = publish(t, who, m, f)
    print(f"answer to {target}" + (f" ({ref})" if ref else "") + ": " + a.text + ("" if rc in (0, EX_NET) else f"   (ship exit {rc})"))


def cmd_questions(a):
    t = load()
    do_pull(t)
    qs = open_questions(read_msgs())
    if a.mine:
        who = me()
        qs = [q for q in qs if q["from"] == who]
    if a.json:
        print(json.dumps([{"id": q["id"], "from": q["from"], "ts": q["ts"], "text": q["text"]} for q in qs]))
        return
    if not qs:
        print("no open questions")
    for q in qs:
        print(f"{q['id']} [{q['ts'][5:16].replace('T', ' ')}] {q['from']}: {q['text']}")
        print(f"   answer: python3 tools/team.py answer {q['from']} \"...\" --q {q['id']}")


def night_info(t):
    n = t.get("night") or {}
    if not n.get("on"):
        return None
    until = n.get("until")
    if until:
        try:
            end = datetime.fromisoformat(until)
            if end.tzinfo is None:
                end = end.astimezone()
            if datetime.now(timezone.utc) >= end:
                return None
        except ValueError:
            pass
    return n


def night_line(t):
    n = night_info(t)
    if not n:
        return ""
    return ("NIGHT SHIFT" + (f" until {n['until']}" if n.get("until") else "") + ": the humans are asleep. Do not wait for them: `team.py ask` every question, "
            "take the safe default (note.py assume) and go on, never end your turn, and keep `docs/MORNING.md` fresh with `team.py morning --write`.")


def cmd_night(a):
    t, who = load(), me()
    if a.state == "on":
        t["night"] = {"on": True, "until": a.until or ""}
    else:
        t.pop("night", None)
    TEAM.write_text(json.dumps(t, indent=2) + "\n")
    m, f = append_msg(who, "night shift " + a.state + ((" until " + a.until) if a.until else ""), "info", "all")
    rc = ship_files(t, who, [".kit/team.json", f.relative_to(ROOT).as_posix()], f"plan: night shift {a.state}")
    print(night_line(t) or "night shift is off" + ("" if rc == 0 else f" (saved locally, ship exit {rc})"))


def cmd_morning(a):
    t = load()
    do_pull(t)
    tasks, msgs = load_tasks(), read_msgs()
    st = states(tasks, msgs)
    ck = clock_info()
    L = ["# Morning report", "", f"Generated {now_iso()}." + (" " + clock_line(ck) if ck else "")]
    cnt = {k: sum(1 for v in st.values() if v == k) for k in ("done", "working", "ready", "blocked", "cut")}
    L += ["", "## Progress", "", ", ".join(f"{k} {v}" for k, v in cnt.items()) + f" of {len(tasks)} tasks. `team.py finished` is " + ("0 (everything is done or cut)." if all(v in ("done", "cut") for v in st.values()) else "not 0 yet.")]
    L += ["", "## Open questions for the humans", ""]
    qs = open_questions(msgs)
    L += [f"- {q['from']} ({q['id']}): {q['text']}  -> `team.py answer {q['from']} \"...\" --q {q['id']}`" for q in qs] or ["- none"]
    L += ["", "## Done recently", ""]
    dn = [m for m in msgs if m.get("type") == "done"][-12:]
    L += [f"- {m['ts'][5:16].replace('T', ' ')} {m['from']}: {m.get('text', '')[:110]}" for m in dn] or ["- nothing"]
    L += ["", "## Blocked or cut", ""]
    L += [f"- {x['id']} {x.get('title', '')} ({st[x['id']]}, {x.get('owner')})" for x in tasks if st[x["id"]] in ("blocked", "cut")] or ["- none"]
    L += ["", "## Assumptions made without you (read these, wrong guesses hide here)", ""]
    try:
        asm = [l.strip() for l in (ROOT / "docs" / "DECISIONS.md").read_text().splitlines() if "ASSUMED" in l.upper()][-15:]
    except OSError:
        asm = []
    L += [("- " + l.lstrip("|- ").strip()[:160]) for l in asm] or ["- none logged"]
    L += ["", "## Silent agents", ""]
    sil = []
    for p in t["members"]:
        last = next((m for m in reversed(msgs) if m["from"] == p), None)
        if not last:
            sil.append(f"- {p}: never said anything")
        else:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(last["ts"])).total_seconds() / 60
            if age > a.silent_min:
                sil.append(f"- {p}: last message {int(age)} minutes ago")
    L += sil or ["- none"]
    text = "\n".join(L) + "\n"
    print(text)
    if a.write:
        (ROOT / "docs").mkdir(exist_ok=True)
        (ROOT / "docs" / "MORNING.md").write_text(text)
        print("written to docs/MORNING.md (not committed)")


# ---- modes (interactive | continuous), the build loop flag, can-stop, preflight (v2.0) ----
def _expired(until):
    if not until:
        return False
    try:
        end = datetime.fromisoformat(until)
        end = end if end.tzinfo else end.astimezone()
        return datetime.now(timezone.utc) >= end
    except ValueError:
        return False


def effective_mode(t=None):
    """(mode, source). This agent's own setting wins; else a team-wide continuous (night shift); else interactive."""
    try:
        lm = json.loads(MODEF.read_text())
    except (OSError, ValueError):
        lm = {}
    if lm.get("mode") in MODES and not _expired(lm.get("until")):
        return lm["mode"], "this agent" + (f", until {lm['until']}" if lm.get("until") else "")
    if t is None and TEAM.exists():
        try:
            t = json.loads(TEAM.read_text())
        except ValueError:
            t = None
    n = night_info(t) if t else None
    if n:
        return "continuous", "team-wide night shift" + (f", until {n['until']}" if n.get("until") else "")
    return "interactive", "default"


def mode_line(t=None):
    mode, src = effective_mode(t)
    if mode == "continuous":
        return (f"MODE continuous ({src}): never ask in chat. A question goes to `team.py ask --task T-xx` (queued) and you take the safe default "
                "(note.py assume) or park that task and go on. End only when finished, STUCK, or nothing workable is left; then list your queued questions.")
    return (f"MODE interactive ({src}): work without stopping; end your turn only with a QUESTION: (after the other ready tasks), "
            "STUCK: (3 failed attempts) or when finished.")


def loop_on():
    try:
        return LOOPF.read_text().strip() == "on"
    except OSError:
        return False


def q_parked(msgs, who):
    """task id -> question id, for tasks this agent parked with team.py ask --task and nobody answered yet"""
    return {q["task"]: q["id"] for q in open_questions(msgs) if q["from"] == who and q.get("task")}


def announce(typ, text):
    if not TEAM.exists() or not me(required=False):
        return
    t, who = load(), me()
    m, f = append_msg(who, text, typ, "all")
    publish(t, who, m, f)


def cmd_mode(a):
    t = load() if TEAM.exists() else None
    who = me(required=False)
    if a.json:
        mode, src = effective_mode(t)
        print(json.dumps({"mode": mode, "source": src, "loop": loop_on(), "me": who, "profile": _profile()}))
        return
    if not a.state:
        print(mode_line(t))
        print("build loop: " + ("on (team-build; the Claude Code Stop hook keeps the agent working)" if loop_on() else "off"))
        return
    if a.all:
        if t is None or not who:
            sys.exit("--all needs .kit/team.json and team.py me")
        if a.state == "continuous":
            t["night"] = {"on": True, "until": a.until or ""}
        else:
            t.pop("night", None)
        TEAM.write_text(json.dumps(t, indent=2) + "\n")
        m, f = append_msg(who, f"team-wide {a.state}" + (f" until {a.until}" if a.until else ""), "mode", "all")
        ship_files(t, who, [".kit/team.json", f.relative_to(ROOT).as_posix()], f"plan: team mode {a.state}")
        if a.state == "interactive":
            try:
                MODEF.unlink()
            except OSError:
                pass
    else:
        MODEF.parent.mkdir(parents=True, exist_ok=True)
        MODEF.write_text(json.dumps({"mode": a.state, "until": a.until or "", "ts": now_iso()}) + "\n")
        try:
            announce("mode", a.state + (f" until {a.until}" if a.until else ""))
        except SystemExit:
            pass
    print(mode_line(t))
    if a.state == "interactive" and t and who:
        qs = [q for q in open_questions(read_msgs()) if q["from"] == who]
        if qs:
            print("QUEUED QUESTIONS: ask the human now, ALL in ONE message (each with its options and your recommendation), then end your turn:")
            for q in qs:
                print(f"  {q['id']}{' (' + q['task'] + ')' if q.get('task') else ''}: {q['text']}")
        print("Also list the assumptions you took meanwhile: grep -i assumed docs/DECISIONS.md")


def _profile():
    try:
        return json.loads((ROOT / "kit.json").read_text()).get("profile", "")
    except (OSError, ValueError):
        return ""


def cmd_loop(a):
    if a.state == "on":
        LOOPF.parent.mkdir(parents=True, exist_ok=True)
        LOOPF.write_text("on\n")
        try:
            STOPST.unlink()
        except OSError:
            pass
        print("build loop ON: keep working task after task. Claude Code's Stop hook now refuses endings that are not allowed (python3 tools/team.py can-stop explains). Off: team.py loop off")
    elif a.state == "off":
        try:
            LOOPF.unlink()
        except OSError:
            pass
        print("build loop OFF: the agent may end its turn freely (use this to pause or to chat).")
    else:
        print("build loop: " + ("on" if loop_on() else "off"))


def _progress_sig():
    import hashlib
    head = out("rev-parse", "HEAD", check=False)
    n = 0
    for f in COMMS.glob("*.jsonl") if COMMS.exists() else []:
        try:
            n += len(f.read_text().splitlines())
        except OSError:
            pass
    dirty = out("status", "--porcelain", check=False)
    return f"{head}:{n}:{hashlib.sha1(dirty.encode()).hexdigest()[:12]}"


def decide_stop(text):
    """(allow, reason). Used by the Claude Code Stop hook (tools/claude_hook.py) and by any supervisor."""
    if not loop_on():
        return True, "build loop is off"
    if not TEAM.exists() or not me(required=False) or not TASKS.exists():
        return True, "no team plan or identity on this machine"
    t, who = load(), me()
    mode, _src = effective_mode(t)
    try:
        do_pull(t)
    except SystemExit:
        pass
    tasks, msgs = load_tasks(), read_msgs()
    st = states(tasks, msgs)
    if all(v in ("done", "cut") for v in st.values()):
        return True, "team finished (every task done or cut)"
    text = text or ""
    if re.search(r"(?m)^\W{0,4}STUCK:", text):
        return True, "STUCK: a failure survived 3 different attempts"
    parked = q_parked(msgs, who)
    ck = clock_info()
    ready = [x for x in tasks if x["owner"] == who and st[x["id"]] in ("ready", "working") and x["id"] not in parked]
    if ck and ck["phase"] == "freeze":
        ready = [x for x in ready if x["priority"] == "must"]
    elif ck and ck["phase"] in ("demo", "over"):
        ready = []
    marks = json.loads(MARKS.read_text()) if MARKS.exists() else {}
    unread = [m for m in msgs if m["_n"] > marks.get(m["_file"], 0) and for_me(m, who)]
    asked = re.search(r"(?m)^\W{0,4}QUESTION:", text) is not None
    if mode == "interactive" and asked and not ready:
        return True, "interactive mode: a QUESTION for the human and nothing else ready"
    try:
        stt = json.loads(STOPST.read_text())
    except (OSError, ValueError):
        stt = {}
    sig = _progress_sig()
    stt = {"sig": sig, "n": stt.get("n", 0) + 1} if stt.get("sig") == sig else {"sig": sig, "n": 0}
    STOPST.write_text(json.dumps(stt))
    cap = 6 if ready or unread else 3
    if stt["n"] >= cap:
        return True, f"no progress (no commit, message or file change) after {stt['n']} reminders: stopping to save quota"
    if ready:
        r = f"Not finished: {len(ready)} task(s) ready for you ({', '.join(x['id'] for x in ready[:6])}). Run python3 tools/team.py next and continue."
        if asked and mode == "interactive":
            r += " Ask only after the other ready tasks are done: record it now with team.py ask --task T-xx (that task is parked), then go on."
        if asked and mode == "continuous":
            r += " CONTINUOUS mode: never ask in chat. Record it with team.py ask --task T-xx (queued), take the safe default (note.py assume) or park that task, go on."
    elif unread:
        r = f"{len(unread)} unread message(s) for you: run python3 tools/team.py inbox, act on them, then team.py next."
    elif ck and ck["phase"] in ("demo", "over"):
        r = "Demo phase: finish the demo-prep list (skill freeze-and-ship: clean-clone test, README, demo script, fallback). When it is done end with STUCK: demo prep complete, or wait for the team: team.py wait."
    elif mode == "continuous":
        r = ("Nothing ready for you right now. Run python3 tools/team.py wait (teammates' work and human answers arrive there), help with review or tests "
             "(skill cross-review), then team.py next. When nothing workable is left at all, end with a summary that lists your queued questions (team.py questions --mine).")
    else:
        r = ("Nothing ready for you right now. Need a human decision? Record it with team.py ask --task T-xx and end with its QUESTION: line. "
             "Otherwise run python3 tools/team.py wait for your teammates, then team.py next.")
    return False, r + f" (mode {mode}; pause the loop: team.py loop off)"


def cmd_can_stop(a):
    text = a.message if a.message is not None else ("" if sys.stdin.isatty() else sys.stdin.read())
    allow, reason = decide_stop(text)
    if a.json:
        print(json.dumps({"allow": allow, "reason": reason}))
    else:
        print(("may stop: " if allow else "keep working: ") + reason)
    sys.exit(0 if allow else 1)


def cmd_preflight(a):
    """Run on every machine before the event. Exit 1 on any FAIL."""
    import socket
    rows = []

    def add(state, name, detail=""):
        rows.append((state, name, detail))
    add("ok" if sys.version_info >= (3, 9) else "FAIL", "python", sys.version.split()[0] + ("" if sys.version_info >= (3, 9) else " (need 3.9+)"))
    if git("rev-parse", "--git-dir", check=False).returncode != 0:
        add("FAIL", "git repository", "not inside a git repository")
        return _pf_print(rows)
    nm, em = out("config", "user.name", check=False), out("config", "user.email", check=False)
    add("ok" if nm and em else "FAIL", "git identity", f"{nm} <{em}>" if nm and em else "git config --global user.name '...' and user.email '...'")
    t = load() if TEAM.exists() else {}
    rem = remote(t) if t else "origin"
    br_ = out("rev-parse", "--abbrev-ref", "HEAD", check=False)
    want = main_branch(t) if t else "main"
    add("ok" if br_ == want else "warn", "branch", br_ if br_ == want else f"on '{br_}', the plan uses '{want}' (git branch -m {br_} {want}, then push {want})")
    url = out("remote", "get-url", rem, check=False)
    if not url:
        add("FAIL", "remote", f"no '{rem}': git remote add {rem} <url> && git push -u {rem} main")
    else:
        add("ok", "remote", url)
        try:
            r = subprocess.run(["git", "ls-remote", "--heads", rem], cwd=ROOT, capture_output=True, text=True, timeout=30,
                               env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
            add("ok" if r.returncode == 0 else "FAIL", "remote reachable (read)", "" if r.returncode == 0 else (r.stderr.strip()[-200:] or "login or network problem"))
            br = out("rev-parse", "--abbrev-ref", "HEAD", check=False) or "main"
            r = subprocess.run(["git", "push", "--dry-run", rem, f"HEAD:refs/heads/{br}"], cwd=ROOT, capture_output=True, text=True, timeout=45,
                               env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
            msg = (r.stderr or "").strip()
            okp = r.returncode == 0 or re.search(r"rejected|fetch first|non-fast-forward", msg)
            add("ok" if okp else "FAIL", "push access (dry run)", "" if okp else msg[-200:] or "no write access")
        except subprocess.TimeoutExpired:
            add("FAIL", "remote reachable (read)", "timed out: network, VPN or a login prompt (set up an SSH key or a credential helper)")
    who = me(required=False)
    if t:
        add("ok" if who in t.get("members", {}) else "warn", "identity (.kit/me)", (who + describe(t, who)) if who in t.get("members", {}) else "not set yet: skill team-build asks (team.py me pK)")
        hp = ROOT / out("rev-parse", "--git-path", "hooks/post-commit", check=False)
        add("ok" if hp.exists() and HOOK_MARK in hp.read_text() else "warn", "ship hook", "installed" if hp.exists() and HOOK_MARK in hp.read_text() else "not yet: team-build installs it (team.py hook install)")
        if who in t.get("members", {}):
            port = port_of(t, who)
            sk = socket.socket()
            try:
                sk.bind(("127.0.0.1", port))
                add("ok", "dev-server port", str(port))
            except OSError:
                add("warn", "dev-server port", f"{port} is busy on this machine (team.py set {who} --port N)")
            finally:
                sk.close()
    else:
        add("warn", "team plan", "no .kit/team.json yet (kickoff / team-plan writes it)")
    ck = clock_info()
    if ck:
        add("ok" if ck["phase"] != "over" else "FAIL", "clock", clock_line(ck))
    elif _profile() == "hackathon":
        add("warn", "clock", "no deadline yet: team.py clock --set 2026-11-15T14:00+02:00")
    tool = a.tool or ((t.get("members", {}).get(who, {}) or {}).get("tool") if t else None)
    found = [x for x in ("agy", "claude", "opencode", "codex") if shutil.which(x)]
    add("ok" if found else "warn", "agent tools installed", ", ".join(found) or "none of agy, claude, opencode, codex on PATH")
    if tool in (None, "claude") and shutil.which("claude"):
        sj = ROOT / ".claude" / "settings.json"
        add("ok" if sj.exists() and "claude_hook.py" in sj.read_text() else "FAIL", "Claude Code settings", ".claude/settings.json with hooks" if sj.exists() else "missing: python3 tools/gen.py")
        try:
            cj = json.loads((Path.home() / ".claude.json").read_text())
            trusted = bool(((cj.get("projects") or {}).get(str(ROOT)) or {}).get("hasTrustDialogAccepted"))
        except (OSError, ValueError):
            trusted = False
        add("ok" if trusted else "warn", "Claude Code trust", "folder trusted" if trusted else "start `claude` here once and accept the trust dialog, or the project permissions and hooks are ignored")
    if tool in (None, "agy") and shutil.which("agy") and (ROOT / "tools" / "agy_allow.py").exists():
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "agy_allow.py"), "--check"], cwd=ROOT, capture_output=True, text=True)
        add("ok" if r.returncode == 0 else "warn", "agy permissions", "rules applied" if r.returncode == 0 else "python3 tools/agy_allow.py --apply, then restart agy")
    if tool in (None, "opencode") and shutil.which("opencode"):
        add("ok", "OpenCode", "opencode.json + .opencode/agents (permissions in each agent file; run /agents to see them)")
    return _pf_print(rows)


def _pf_print(rows):
    w = max(len(r[1]) for r in rows)
    for state, name, detail in rows:
        print(f"  {state:5} {name:<{w}}  {detail}")
    bad = [r for r in rows if r[0] == "FAIL"]
    print("preflight: " + ("FAILED (" + ", ".join(r[1] for r in bad) + ")" if bad else "OK"))
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="c", required=True)
    p = sub.add_parser("init"); p.add_argument("--member", action="append"); p.add_argument("--integration"); p.add_argument("--people", type=int)
    p.add_argument("--mode", choices=["trunk", "branch"]); p.add_argument("--demo")
    p.add_argument("--shared", action="append"); p.add_argument("--main", default="main"); p.set_defaults(f=cmd_init)
    p = sub.add_parser("assign"); p.add_argument("name"); p.add_argument("paths"); p.add_argument("--add", action="store_true"); p.set_defaults(f=cmd_assign)
    p = sub.add_parser("ship"); p.add_argument("--quiet", action="store_true"); p.set_defaults(f=cmd_ship)
    sub.add_parser("pull").set_defaults(f=cmd_pull)
    p = sub.add_parser("hook"); p.add_argument("action", choices=["install", "remove", "status"]); p.set_defaults(f=cmd_hook)
    p = sub.add_parser("say"); p.add_argument("text"); p.add_argument("--to"); p.add_argument("--task")
    p.add_argument("--type", default="info", choices=["info", "question", "blocked", "handoff", "done", "start"]); p.add_argument("--files"); p.set_defaults(f=cmd_say)
    p = sub.add_parser("start"); p.add_argument("task"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_start)
    p = sub.add_parser("done"); p.add_argument("task"); p.add_argument("--note"); p.add_argument("--files"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_done)
    p = sub.add_parser("inbox"); p.add_argument("--peek", action="store_true"); p.add_argument("--no-pull", action="store_true"); p.set_defaults(f=cmd_inbox)
    sub.add_parser("board").set_defaults(f=cmd_board)
    p = sub.add_parser("next"); p.add_argument("--json", action="store_true"); p.add_argument("--no-pull", action="store_true"); p.set_defaults(f=cmd_next)
    p = sub.add_parser("wait"); p.add_argument("--for", dest="for_"); p.add_argument("--timeout", type=int, default=300); p.add_argument("--interval", type=float, default=20); p.set_defaults(f=cmd_wait)
    sub.add_parser("plan-check").set_defaults(f=cmd_plan_check)
    p = sub.add_parser("clock"); p.add_argument("--set"); p.add_argument("--freeze-min", type=int); p.set_defaults(f=cmd_clock)
    sub.add_parser("finished").set_defaults(f=cmd_finished)
    p = sub.add_parser("prio"); p.add_argument("task"); p.add_argument("level", choices=["must", "should", "nice", "cut"]); p.add_argument("--why"); p.set_defaults(f=cmd_prio)
    p = sub.add_parser("me"); p.add_argument("name", nargs="?"); p.set_defaults(f=cmd_me)
    p = sub.add_parser("set"); p.add_argument("name"); p.add_argument("--role"); p.add_argument("--human"); p.add_argument("--port", type=int); p.add_argument("--base-port", type=int); p.add_argument("--new", action="store_true"); p.add_argument("--tool"); p.set_defaults(f=cmd_set)
    p = sub.add_parser("port"); p.add_argument("name", nargs="?"); p.add_argument("--env", action="store_true"); p.set_defaults(f=cmd_port)
    p = sub.add_parser("clone-as"); p.add_argument("name"); p.add_argument("--dir"); p.set_defaults(f=cmd_clone)
    p = sub.add_parser("ask"); p.add_argument("text"); p.add_argument("--options"); p.add_argument("--rec"); p.add_argument("--task"); p.set_defaults(f=cmd_ask)
    p = sub.add_parser("answer"); p.add_argument("agent"); p.add_argument("text"); p.add_argument("--q"); p.set_defaults(f=cmd_answer)
    p = sub.add_parser("questions"); p.add_argument("--mine", action="store_true"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_questions)
    p = sub.add_parser("night"); p.add_argument("state", choices=["on", "off"]); p.add_argument("--until"); p.set_defaults(f=cmd_night)
    p = sub.add_parser("morning"); p.add_argument("--write", action="store_true"); p.add_argument("--silent-min", type=int, default=45); p.set_defaults(f=cmd_morning)
    p = sub.add_parser("mode"); p.add_argument("state", nargs="?", choices=list(MODES)); p.add_argument("--until"); p.add_argument("--all", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_mode)
    p = sub.add_parser("loop"); p.add_argument("state", nargs="?", choices=["on", "off", "status"], default="status"); p.set_defaults(f=cmd_loop)
    p = sub.add_parser("can-stop"); p.add_argument("--message"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_can_stop)
    p = sub.add_parser("preflight"); p.add_argument("--tool", choices=list(TOOLS)); p.set_defaults(f=cmd_preflight)
    sub.add_parser("status").set_defaults(f=cmd_status)
    p = sub.add_parser("claim"); p.add_argument("task"); p.add_argument("--worktree", action="store_true"); p.set_defaults(f=cmd_claim)
    p = sub.add_parser("release"); p.add_argument("task"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_release)
    sub.add_parser("check-owned").set_defaults(f=cmd_check_owned)
    p = sub.add_parser("sync"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_sync)
    p = sub.add_parser("push"); p.add_argument("--pr", action="store_true"); p.add_argument("--skip-tests", action="store_true"); p.set_defaults(f=cmd_push)
    p = sub.add_parser("land"); p.add_argument("task"); p.add_argument("--skip-tests", action="store_true"); p.set_defaults(f=cmd_land)
    p = sub.add_parser("start-prompt"); p.add_argument("name"); p.set_defaults(f=cmd_start_prompt)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
