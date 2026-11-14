#!/usr/bin/env python3
"""smoke.py - does the documented quickstart really work from a fresh checkout?

Clones the COMMITTED repo into a temp directory (so untracked, ignored and uncommitted files are absent,
exactly like a fresh clone), runs the quickstart command, and polls every URL it promises.

kit.json:
  "smoke": {
    "prepare": "make setup",                 optional, run once in the clone (install dependencies)
    "cmd": "make demo",                      the ONE documented command that must bring everything up
    "stop": "docker compose down",           optional cleanup command
    "ready_urls": ["http://localhost:8000/healthz", "http://localhost:3000"],
    "checks": [{"url": "http://localhost:8000/api/v1/fleet", "status": 200, "contains": "devices"}],
    "timeout": 180
  }
Catches: a demo that starts only the backend, seed data that fails the system's own validators (add a
check that logs in with the documented credentials), a required file that is not committed, a busy port.
Usage: python3 tools/smoke.py [--keep] [--allow-busy]      exit 0 = PASS
"""
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path.cwd()


def port_open(url):
    u = urlparse(url)
    port = u.port or (443 if u.scheme == "https" else 80)
    try:
        with socket.create_connection((u.hostname or "localhost", port), timeout=0.5):
            return True
    except OSError:
        return False


def fetch(url, timeout=3):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read(200000).decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read(2000).decode("utf-8", "ignore")
    except Exception as e:  # connection refused, timeout, reset
        return 0, str(e)


def tail(path, n=12):
    try:
        return "\n".join(Path(path).read_text(errors="ignore").splitlines()[-n:])
    except Exception:
        return ""


def main():
    keep = "--keep" in sys.argv
    allow_busy = "--allow-busy" in sys.argv
    kj = ROOT / "kit.json"
    sm = (json.loads(kj.read_text()) if kj.exists() else {}).get("smoke", {})
    if not sm.get("cmd"):
        print("SMOKE FAIL: kit.json smoke.cmd is empty: no documented quickstart command to test")
        return 1
    timeout = int(sm.get("timeout", 180))
    urls = sm.get("ready_urls", [])
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if dirty:
        print(f"note: {len(dirty.splitlines())} uncommitted or untracked paths are NOT in the clone (that is the point)")
    tmp = Path(tempfile.mkdtemp(prefix="kit-smoke-"))
    clone = tmp / "clone"
    r = subprocess.run(["git", "clone", "--quiet", str(ROOT), str(clone)], capture_output=True, text=True)
    if r.returncode != 0:
        subprocess.run(["rm", "-rf", str(tmp)])
        print("SMOKE FAIL: git clone failed:", r.stderr.strip()[:200])
        return 1
    busy = [u for u in urls if port_open(u)]
    if busy and not allow_busy:
        if not keep:
            subprocess.run(["rm", "-rf", str(tmp)])
        print(f"SMOKE FAIL: these ports are already in use, so the result would be meaningless: {busy}. Stop the old run or add a port fallback to the demo command.")
        return 1
    env = {**os.environ, **{k: str(v) for k, v in sm.get("env", {}).items()}}
    log = tmp / "run.log"
    proc = None
    ok = False
    reason = ""
    t0 = time.time()
    try:
        if sm.get("prepare"):
            p = subprocess.run(sm["prepare"], shell=True, cwd=clone, env=env, capture_output=True, text=True, timeout=timeout * 3)
            if p.returncode != 0:
                reason = f"prepare `{sm['prepare']}` failed (exit {p.returncode}): " + (p.stdout + p.stderr).strip()[-300:]
                raise RuntimeError(reason)
        with open(log, "w") as lf:
            proc = subprocess.Popen(sm["cmd"], shell=True, cwd=clone, env=env, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        pending = set(urls)
        status = {}
        while time.time() - t0 < timeout:
            for u in list(pending):
                code, _ = fetch(u)
                status[u] = code
                if 0 < code < 400:
                    pending.discard(u)
            if not pending:
                break
            rc = proc.poll()
            if rc not in (None, 0):
                reason = f"`{sm['cmd']}` exited early with {rc} before everything was up. Log tail:\n{tail(log)}"
                raise RuntimeError(reason)
            time.sleep(1)
        if pending:
            reason = f"not reachable within {timeout}s: {sorted(pending)} (last status {status}). The quickstart does not start everything it promises. Log tail:\n{tail(log)}"
            raise RuntimeError(reason)
        for ch in sm.get("checks", []):
            code, body = fetch(ch["url"])
            if code != ch.get("status", 200):
                reason = f"check {ch['url']}: expected {ch.get('status', 200)}, got {code}: {body[:160]}"
                raise RuntimeError(reason)
            if ch.get("contains") and ch["contains"] not in body:
                reason = f"check {ch['url']}: response does not contain {ch['contains']!r}"
                raise RuntimeError(reason)
        ok = True
    except RuntimeError:
        pass
    except subprocess.TimeoutExpired:
        reason = "a quickstart step timed out"
    finally:
        if proc and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                time.sleep(2)
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        if sm.get("stop"):
            subprocess.run(sm["stop"], shell=True, cwd=clone, env=env, capture_output=True)
        if not keep:
            subprocess.run(["rm", "-rf", str(tmp)])
    secs = time.time() - t0
    if ok:
        print(f"SMOKE PASS in {secs:.0f}s from a clean clone: {len(urls)} urls up, {len(sm.get('checks', []))} checks")
        return 0
    print(f"SMOKE FAIL after {secs:.0f}s: {reason}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
