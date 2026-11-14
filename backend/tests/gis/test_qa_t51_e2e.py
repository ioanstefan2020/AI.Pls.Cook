"""QA T-51 (R-p1-002): unmocked end to end. A real uvicorn process, real HTTP multipart, a real PostgreSQL
test database (TEST_DB, default gridtrust_test), then a second process to check the restart restore.
Also regression tests for GeoJSON that is valid JSON but not an object (was a 500)."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gridtrust import db
from gridtrust.main import app

BACKEND = Path(__file__).resolve().parents[2]
GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [26.065, 44.28]},
            "properties": {
                "id": "PT-QA",
                "kind": "transformer_post",
                "Denumire": "PT ăîș",
                "nested": {"a": [1]},
            },
        },
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [26.066, 44.28]},
            "properties": {"id": "P-QA"},
        },
    ],
}


def _reachable() -> bool:
    try:
        with db.connect("postgres") as conn:
            conn.execute("select 1")
        return True
    except Exception:
        return False


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _multipart(fields: dict[str, str], filename: str, data: bytes) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    out = b""
    for k, v in fields.items():
        out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    out += f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n\r\n'.encode()
    out += data + f"\r\n--{b}--\r\n".encode()
    return out, f"multipart/form-data; boundary={b}"


def _req(
    url: str, data: bytes | None = None, ctype: str | None = None, method: str = "GET"
) -> tuple[int, dict]:
    r = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": ctype} if ctype else {}
    )
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


class Server:
    def __init__(self, env: dict[str, str]) -> None:
        self.port = _free_port()
        self.base = f"http://127.0.0.1:{self.port}/api"
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "gridtrust.main:app", "--port", str(self.port)],
            cwd=BACKEND,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(120):
            try:
                urllib.request.urlopen(self.base + "/gis/datasets", timeout=1)
                return
            except Exception:
                time.sleep(0.5)
        self.stop()
        raise RuntimeError("server did not start")

    def stop(self) -> None:
        self.proc.terminate()
        self.proc.wait(timeout=30)


def test_e2e_upload_activate_restart_real_db(tmp_path):
    if not _reachable():
        pytest.skip("PostgreSQL not reachable at DATABASE_URL: run `make db` first")
    name = os.environ.get("TEST_DB", "gridtrust_test")
    db.migrate(name)
    db.reset(name)
    env = {k: v for k, v in os.environ.items() if k != "NETWORK_DIR"}
    env.update(DATABASE_URL=db.database_url(name), GIS_DATASETS_DIR=str(tmp_path / "ds"))
    srv = Server(env)
    try:
        body, ctype = _multipart(
            {"name": "QA e2e", "role": "legacy"}, "qa.geojson", json.dumps(GEOJSON).encode()
        )
        code, up = _req(srv.base + "/gis/upload", body, ctype, "POST")
        assert code == 200, up
        assert set(up) == {"dataset_id", "name", "n_nodes", "n_edges", "warnings"}
        assert (up["n_nodes"], up["n_edges"]) == (2, 0)
        code, act = _req(srv.base + f"/gis/datasets/{up['dataset_id']}/activate", method="POST")
        assert code == 200, act
        assert isinstance(act["open_discrepancies"], int), act
        assert act["warnings"] == []
        _, net = _req(srv.base + "/network")
        assert sorted(f["properties"]["id"] for f in net["nodes"]["features"]) == ["P-QA", "PT-QA"]
        _, asset = _req(srv.base + "/assets/PT-QA")
        assert asset["asset"]["attrs"]["raw"] == GEOJSON["features"][0]["properties"]
        with db.connect(name) as conn:
            row = conn.execute("select count(*) as n from gold.discrepancies where status='open'").fetchone()
        n_open = row["n"] if isinstance(row, dict) else row[0]
        assert n_open == act["open_discrepancies"]
    finally:
        srv.stop()
    srv = Server(env)  # restart: the active dataset comes back
    try:
        _, lst = _req(srv.base + "/gis/datasets")
        assert lst["active"] == up["dataset_id"]
        _, net = _req(srv.base + "/network")
        assert sorted(f["properties"]["id"] for f in net["nodes"]["features"]) == ["P-QA", "PT-QA"]
    finally:
        srv.stop()


@pytest.mark.parametrize(
    "content", [b"[]", b"null", b'"x"', b"42", b'{"type":"FeatureCollection","features":[1]}']
)
def test_geojson_not_an_object_is_400_not_500(tmp_path, monkeypatch, content):
    monkeypatch.setenv("GIS_DATASETS_DIR", str(tmp_path / "ds"))
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/api/gis/upload", files={"file": ("x.geojson", content)}, data={"role": "legacy"})
    assert r.status_code == 400, (r.status_code, r.text)
    assert not any((tmp_path / "ds").glob("ds-*")), "failed upload must not leave a dataset folder"
