#!/usr/bin/env python3
"""keepalive.py - OPTIONAL supervisor: restarts the agent when it ends a turn without a QUESTION.

  python3 tools/keepalive.py [--me pK] [--every 30] [--max-runs 200] [--print-timeout 7200] [--answer "text"] [--dry-run]

An agent cannot restart itself: when its turn ends, it sits idle. This loop (one per machine, in its own terminal) pulls,
stops when `team.py finished` is 0, otherwise runs `agy -p "<continue as pK>" --output-format json` in this folder, keeps the
conversation id in .kit/keepalive.json and asks again when the run ends. It STOPS and prints the question when the agent's last line
starts with QUESTION: (answer it with --answer "..." on the next start, or in agy itself). Stop file: .kit/keepalive.stop.
With --wait-answer it records the question (team.py ask), waits for `team.py answer pK "..."` from any machine and restarts the agent with the answer, instead of exiting.
Exit codes: 0 finished, 10 the agent has a question (without --wait-answer), 11 stopped (stop file or --max-runs), 12 agy keeps failing.
Policy caveat, UNRESOLVED (Google forum, Nov 2026): headless agy is supported for direct scripting, but wrapping it in another
agent is not allowed on consumer plans, and one reply says unattended high-frequency polling loops are not fine. This script runs
agy only after the previous run ended, at most once per --every seconds (backoff when runs are short). It uses the same account quota.
Read Google's current terms before using it; it is off unless you start it.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path.cwd()
STATE = ROOT / ".kit" / "keepalive.json"
STOP = ROOT / ".kit" / "keepalive.stop"
TEAM = [sys.executable, str(ROOT / "tools" / "team.py")]


def team(*args):
    return subprocess.run(TEAM + list(args), capture_output=True, text=True, cwd=ROOT)


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save_state(d):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(d, indent=2) + "\n")


def last_line(text):
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    return lines[-1] if lines else ""


def question_of(text):
    """the QUESTION: block at the end of a message, or ''"""
    lines = (text or "").splitlines()
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip().startswith("QUESTION:"):
            return "\n".join(lines[i:]).strip()
    return ""


def main():
    ap = argparse.ArgumentParser(description="restart the team-build agent until the team is finished")
    ap.add_argument("--me")
    ap.add_argument("--every", type=int, default=30, help="minimum seconds between runs")
    ap.add_argument("--max-runs", type=int, default=200)
    ap.add_argument("--print-timeout", type=int, default=0, help="seconds per run (0 = none)")
    ap.add_argument("--agy", default="agy")
    ap.add_argument("--answer", help="your answer to the agent's last question")
    ap.add_argument("--prompt")
    ap.add_argument("--wait-answer", action="store_true",
                    help="on a QUESTION: record it (team.py ask), wait until a human answers with team.py answer, then restart the agent with the answer")
    ap.add_argument("--poll", type=int, default=30, help="seconds between answer checks (--wait-answer)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    mef = ROOT / ".kit" / "me"
    me = a.me or (mef.read_text().strip() if mef.exists() else "")
    if not me:
        print("which person are you? run: python3 tools/team.py me pK   (or --me pK)")
        return 2
    base = a.prompt or (f"You are {me}. Continue the hackathon: use skill team-build. Re-read AGENTS.md, docs/PLAN-SPLIT.md and docs/CONTRACTS.md, "
                        "run team.py inbox and team.py next, and keep going without stopping until team.py finished exits 0 or you have a real "
                        "QUESTION: (last line starts with QUESTION:).")
    st = load_state()
    answer = a.answer
    errors, gap, runs = 0, a.every, 0
    print("keepalive: policy caveat (see --help): headless agy wrappers may not be allowed on consumer plans. Stop file: .kit/keepalive.stop")
    while runs < a.max_runs:
        if STOP.exists():
            print("keepalive: stop file found")
            return 11
        team("pull")
        if team("finished").returncode == 0:
            print("keepalive: team.py finished is 0: everything is done or cut")
            return 0
        prompt = base if not answer else f"The human answers your question: {answer}\nRecord it (tools/note.py decision) and continue.\n\n{base}"
        cmd = [a.agy, "-p", prompt, "--output-format", "json"]
        if st.get("conversation_id"):
            cmd += ["--conversation", st["conversation_id"]]
        if a.print_timeout:
            cmd += ["--print-timeout", str(a.print_timeout)]
        if a.dry_run:
            print("would run:", " ".join(repr(c) if " " in c else c for c in cmd))
            return 0
        runs += 1
        t0 = time.time()
        print(f"keepalive: run {runs} as {me}")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
            out, rc = r.stdout, r.returncode
        except OSError as e:
            print(f"keepalive: cannot run {a.agy}: {e}")
            return 12
        answer = None
        env = {}
        try:
            env = json.loads(out)
        except Exception:
            for line in reversed(out.splitlines()):
                try:
                    env = json.loads(line)
                    break
                except Exception:
                    continue
        if isinstance(env, dict) and env.get("conversation_id"):
            st["conversation_id"] = env["conversation_id"]
            save_state(st)
        status = str(env.get("status", "")) if isinstance(env, dict) else ""
        text = env.get("response", "") if isinstance(env, dict) else ""
        if not text:
            text = out
        if rc != 0 or status in ("ERROR", "INVALID"):
            errors += 1
            print(f"keepalive: run failed (exit {rc}, status {status or '?'}): {last_line(r.stderr or out)[:200]}")
            if errors >= 3:
                print("keepalive: 3 failures in a row: log in to agy interactively once, check quota and permissions, then start again")
                return 12
        else:
            errors = 0
        q = question_of(text)
        if q:
            print("keepalive: the agent has a question for the humans:\n" + q)
            if not a.wait_answer:
                print('answer it in agy, or restart with: python3 tools/keepalive.py --answer "..."  (or --wait-answer next time)')
                return 10
            mine = team("questions", "--mine", "--json")
            try:
                open_q = json.loads(mine.stdout or "[]")
            except ValueError:
                open_q = []
            if not open_q:
                team("ask", q[len("QUESTION:"):].strip()[:1500] or "question in the agent's chat")
            print(f'keepalive: waiting for: python3 tools/team.py answer {me} "..."   (checking every {a.poll}s)')
            while not STOP.exists():
                time.sleep(a.poll)
                team("pull")
                try:
                    still = json.loads(team("questions", "--mine", "--json").stdout or "[]")
                except ValueError:
                    still = [1]
                if not still:
                    break
            if STOP.exists():
                return 11
            got = team("inbox").stdout.strip()
            answer = got or "answered, see team.py inbox"
            print("keepalive: answered, restarting the agent")
            continue
        gap = a.every if time.time() - t0 > 60 else min(max(gap * 2, a.every), 300)
        time.sleep(gap)
    print("keepalive: max runs reached")
    return 11


if __name__ == "__main__":
    sys.exit(main())
