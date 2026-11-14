"""QA (T-10/T-11/T-12) unmocked end to end: ingest CLI as a subprocess -> network folder outside the repo
-> real uvicorn process on port 3095 -> HTTP requests over a real socket. No TestClient, no mocks."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from gridtrust.contracts.network import load_network

REPO = Path(__file__).resolve().parents[3]
BACKEND = REPO / "backend"
KMZ = BACKEND / "tests" / "ingest" / "sample_like.kmz"
PORT = 3095
BASE = f"http://127.0.0.1:{PORT}"

NODE_FIELDS = {"id", "kind", "voltage", "geom_m", "code", "name", "attrs", "zone_id", "source"}
NODE_FIELDS |= {"gis_last_update"}
EDGE_FIELDS = {"id", "kind", "voltage", "from_node", "to_node", "length_m", "attrs", "spec_code", "zone_id"}
EDGE_FIELDS |= {"gis_last_update"}
EXTRA = {"trust", "band", "coverage", "synthetic_evidence"}


def _get(path: str) -> tuple[int, str, bytes]:
    try:
        r = urllib.request.urlopen(BASE + path, timeout=10)
        return r.status, r.headers.get("content-type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", ""), e.read()


def _json(path: str):
    s, _, b = _get(path)
    assert s == 200, (path, s, b[:200])
    return json.loads(b)


@pytest.fixture(scope="module")
def net_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("qa-net")
    r = subprocess.run(
        [sys.executable, "-m", "gridtrust.ingest", "--mode", "overlay", "--sample", str(KMZ)]
        + ["--out", str(out)],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr
    assert "mode=overlay" in r.stdout, r.stdout
    return out


@pytest.fixture(scope="module")
def server(net_dir):
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            pytest.skip(f"port {PORT} busy")
    env = {**os.environ, "NETWORK_DIR": str(net_dir), "PORT": str(PORT)}
    p = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "gridtrust.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=BACKEND,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                if _get("/api/health")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.2)
        else:
            pytest.fail("server did not start")
        yield BASE
    finally:
        p.terminate()
        p.wait(timeout=10)


def test_ingest_output_is_consistent(net_dir):
    m = load_network(str(net_dir))
    nodes = {n.id for n in m.nodes()}
    ids = [n.id for n in m.nodes()] + [e.id for e in m.edges()]
    assert len(ids) == len(set(ids))
    assert all(e.from_node in nodes and e.to_node in nodes for e in m.edges())
    assert m.get("E-0451") is not None
    pts = [n.id for n in m.nodes() if n.kind == "transformer_post" and n.id.startswith("N-S-")]
    assert pts == ["N-S-PT-0001"]
    sps = [n.id for n in m.nodes() if n.kind == "service_point" and n.id.startswith("N-S-")]
    assert sps and all(m.upstream_path(sp)[-1] == "N-S-PT-0001" for sp in sps)
    fixture_codes = {c.code for c in load_network(str(REPO / "data" / "fixtures" / "mini")).clients()}
    for c in m.clients():
        assert c.code in fixture_codes or (c.code.startswith("C-S-") and (c.pod or "").startswith("POD-S-"))


def test_e2e_network_layers_shape(server):
    d = _json("/api/network")
    assert set(d) == {"nodes", "edges", "clients"}
    assert all(d[k]["type"] == "FeatureCollection" for k in d)
    node_ids = {f["properties"]["id"] for f in d["nodes"]["features"]}
    assert "N-S-PT-0001" in node_ids and "N-PT-0012" in node_ids
    for f in d["nodes"]["features"]:
        assert set(f["properties"]) == NODE_FIELDS | EXTRA and f["geometry"]["type"] == "Point"
    for f in d["edges"]["features"]:
        assert set(f["properties"]) == EDGE_FIELDS | EXTRA and f["geometry"]["type"] == "LineString"
        assert isinstance(f["properties"]["synthetic_evidence"], bool)


def test_e2e_bbox(server):
    full = _json("/api/network")
    part = _json("/api/network?bbox=26.1015,44.4295,26.1030,44.4310")
    assert 0 < len(part["nodes"]["features"]) < len(full["nodes"]["features"])
    for bad in ("1,2,3", "a,b,c,d", "1,2,3,4,5"):
        assert _get("/api/network?bbox=" + bad)[0] == 422


def test_e2e_asset_detail(server):
    a = _json("/api/assets/E-0451")
    assert a["asset_type"] == "edge" and a["techspec"]["spec_code"] == "TS-88812"
    assert set(a) == {"asset", "asset_type", "techspec", "trust"} | {
        "observations",
        "decisions",
        "discrepancies",
        "imagery",  # additive, CONTRACTS.md section 5 (T-55)
        "street_view",
    }
    assert _json("/api/assets/N-S-PT-0001")["asset_type"] == "node"
    s, ct, _ = _get("/api/assets/NOPE")
    assert s == 404 and ct.startswith("application/json")
    s, ct, _ = _get("/api/assets/" + urllib.parse.quote("E/0451", safe=""))
    assert s == 404 and ct.startswith("application/json")


def test_e2e_zones(server):
    z = _json("/api/zones")
    assert z["type"] == "FeatureCollection" and len(z["features"]) == 4
    ids = {f["properties"]["id"] for f in z["features"]}
    assert "Z-N-S-PT-0001" in ids
    for f in z["features"]:
        assert f["geometry"]["type"] == "Polygon"
        assert {"n_assets", "n_clients", "trust"} <= set(f["properties"])
        assert "geom" not in f["properties"]


@pytest.mark.parametrize(
    ("q", "expect"),
    [("N-S-PT-0001", "N-S-PT-0001"), ("POD-S-000001", "N-S-SP-0001"), ("sintetica", "N-S-SP-0001")],
)
def test_e2e_search(server, q, expect):
    r = _json("/api/search?q=" + urllib.parse.quote(q))["results"]
    assert expect in [x["id"] for x in r]


def test_e2e_search_edges(server):
    assert _json("/api/search?q=")["results"] == []
    assert len(_json("/api/search?q=N-")["results"]) == 20
    for q in ("(", "[", ".*", "\\", "%"):
        assert _get("/api/search?q=" + urllib.parse.quote(q))[0] == 200
    assert _get("/api/search?q=" + "x" * 100)[0] == 200
    assert _get("/api/search?q=" + "x" * 101)[0] == 422


def test_e2e_topology_and_spa(server):
    t = _json("/api/topology")
    assert t["counts"]["zones"] == 4 and t["broken_edges"] == []
    s, ct, _ = _get("/api/does-not-exist")
    assert s == 404 and ct.startswith("application/json")
    if (REPO / "frontend" / "dist" / "index.html").exists():
        s, ct, b = _get("/")
        assert s == 200 and ct.startswith("text/html") and b"<html" in b.lower()


def test_qa_bug_bare_api_path_is_not_spa(server):
    """CONTRACTS 3: unknown /api paths return 404, never the SPA.
    Bare /api currently returns index.html (200)."""
    if not (REPO / "frontend" / "dist" / "index.html").exists():
        pytest.skip("no frontend build: SPA fallback not mounted")
    s, ct, _ = _get("/api")
    assert s == 404 and not ct.startswith("text/html")
