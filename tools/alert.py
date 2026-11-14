#!/usr/bin/env python3
"""alert.py - tells the humans when an agent needs them, so nobody has to stare at terminals.

  python3 tools/alert.py [--ntfy TOPIC] [--cmd 'notify-send {title} {body}'] [--every 60] [--silent-min 45] [--once] [--dry-run]

Watches the team (git pull, then docs/comms) and alerts ONCE for each: a new question an agent asked with `team.py ask`
(or a `blocked` message), a clock phase change (freeze, demo, over), a silent agent (no message for --silent-min minutes),
and everything finished. Always printed in the terminal (with a bell). Extra channels, any combination:
  --ntfy TOPIC   a push to the free ntfy.sh app on your phone (https://ntfy.sh, install the app, subscribe to TOPIC). The topic
                 name is the only protection: use a long random one, e.g. ntfy-hack-7f3a9c2e41b8. Question texts are sent in
                 clear text: the kit never puts secrets in questions, keep it that way. UNVERIFIED here: no phone was used.
  --ntfy-server URL  your own ntfy server instead of https://ntfy.sh
  --cmd CMD      any command; {title} and {body} are replaced (notify-send on Linux, osascript on macOS, a curl to Telegram ...)
Answer from any machine: python3 tools/team.py answer pK "text" --q <id>. State: .kit/alert-seen.json (local).
Run it on ONE machine, or on every human's own machine with its own topic: it is read-only except for the pull.
"""
import argparse
import json
import re
import shlex
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import team  # noqa: E402

SEEN = team.ROOT / ".kit" / "alert-seen.json"


def load_seen():
    try:
        return json.loads(SEEN.read_text())
    except Exception:
        return {}


def save_seen(d):
    SEEN.parent.mkdir(exist_ok=True)
    SEEN.write_text(json.dumps(d))


def notify(a, title, body):
    print(f"\a[alert] {title}: {body}", flush=True)
    if a.dry_run:
        return
    if a.ntfy:
        url = a.ntfy_server.rstrip("/") + "/" + a.ntfy
        try:
            req = urllib.request.Request(url, data=body.encode("utf-8"), method="POST",
                                         headers={"Title": re.sub(r"[^\x20-\x7e]", "?", title)[:80]})
            urllib.request.urlopen(req, timeout=8).read()
        except Exception as e:  # a failed push must not stop the watcher
            print(f"[alert] ntfy failed: {e}", flush=True)
    if a.cmd:
        parts = [x.replace("{title}", title).replace("{body}", body) for x in shlex.split(a.cmd)]
        try:
            subprocess.run(parts, timeout=15, capture_output=True)
        except Exception as e:
            print(f"[alert] command failed: {e}", flush=True)


def scan(a, seen):
    t = team.load()
    team.do_pull(t)
    msgs = team.read_msgs()
    events = []
    for q in team.open_questions(msgs):
        if q["id"] not in seen.setdefault("questions", []):
            seen["questions"].append(q["id"])
            events.append((f"{q['from']} needs an answer", q["text"][:300] + f"  | answer: team.py answer {q['from']} \"...\" --q {q['id']}"))
    for m in msgs:
        if m.get("type") == "blocked" and m["id"] not in seen.setdefault("blocked", []):
            seen["blocked"].append(m["id"])
            events.append((f"{m['from']} is blocked", m.get("text", "")[:300]))
    ck = team.clock_info()
    if ck and ck["phase"] != seen.get("phase"):
        if seen.get("phase") is not None or ck["phase"] != "build":
            events.append((f"clock: {ck['phase']}", team.clock_line(ck)))
        seen["phase"] = ck["phase"]
    now = datetime.now(timezone.utc)
    quiet = seen.setdefault("silent", {})
    for p in t["members"]:
        last = next((m for m in reversed(msgs) if m["from"] == p), None)
        if not last:
            continue
        age = (now - datetime.fromisoformat(last["ts"])).total_seconds() / 60
        if age > a.silent_min and quiet.get(p) != last["id"]:
            quiet[p] = last["id"]
            events.append((f"{p} is silent", f"no message for {int(age)} minutes (last: {last.get('text', '')[:80]})"))
    try:
        tasks = team.load_tasks()
        st = team.states(tasks, msgs)
        if tasks and all(v in ("done", "cut") for v in st.values()) and not seen.get("finished"):
            seen["finished"] = True
            events.append(("everything is finished", "team.py finished is 0: run the final gate, README and demo rehearsal"))
    except SystemExit:
        pass
    return events


def main():
    ap = argparse.ArgumentParser(description="alerts for the humans of a hackathon team")
    ap.add_argument("--ntfy")
    ap.add_argument("--ntfy-server", default="https://ntfy.sh")
    ap.add_argument("--cmd")
    ap.add_argument("--every", type=int, default=60)
    ap.add_argument("--silent-min", type=int, default=45)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="print only, send nothing")
    a = ap.parse_args()
    print(f"alert: watching every {a.every}s" + (f", ntfy topic {a.ntfy}" if a.ntfy else "") + (", command" if a.cmd else "") + " (Ctrl-C stops)")
    while True:
        seen = load_seen()
        for title, body in scan(a, seen):
            notify(a, title, body)
        save_seen(seen)
        if a.once:
            return 0
        time.sleep(a.every)


if __name__ == "__main__":
    sys.exit(main())
