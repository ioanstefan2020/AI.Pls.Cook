"""QA additions for R-p1-008 / T-53 (routing): contract shape, offline, fallbacks, concurrency, e2e.

Most tests fake HTTP with httpx.MockTransport (MOCKED). test_e2e_uvicorn_offline starts the real
server in a subprocess with no fakes (REAL, offline path). test_live_osrm runs only with
GRIDTRUST_LIVE=1 (one real OSRM call).
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from gridtrust import routing
from gridtrust.main import app
from gridtrust.network.store import reload_network
from gridtrust.routing import access, osrm, roads

ASSET = "N-CD-0031"
CONTRACT_KEYS = {
    "asset_id",
    "access_point",
    "access_distance_m",
    "route",
    "distance_m",
    "duration_s",
    "router",
    "nav_url",
    "street_view_url",
}
BACKEND = Path(__file__).resolve().parents[2]


class Net:
    """Programmable fake for Overpass + OSRM; records every request."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.times: list[float] = []
        self.overpass: httpx.Response = httpx.Response(200, json={"elements": []})
        self.osrm = lambda req: httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "geometry": {"type": "LineString", "coordinates": [[26.1, 44.43], [26.1026, 44.431]]},
                        "distance": 300.0,
                        "duration": 60.0,
                    }
                ],
            },
        )

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.host)
        self.times.append(time.monotonic())
        if "overpass" in request.url.host:
            return self.overpass
        return self.osrm(request)


@pytest.fixture
def net(monkeypatch, tmp_path):
    monkeypatch.setenv("NETWORK_DIR", "data/fixtures/mini")
    monkeypatch.setenv("ROUTING_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("ROUTING_OFFLINE", raising=False)
    reload_network()
    n = Net()
    monkeypatch.setattr(routing, "_transport", httpx.MockTransport(n))
    monkeypatch.setattr(osrm, "_sleep", lambda s: None)
    monkeypatch.setattr(osrm, "_last_call", 0.0)
    roads.clear_memo()
    yield n
    roads.clear_memo()
    monkeypatch.delenv("NETWORK_DIR")
    reload_network()


@pytest.fixture
def client(net):
    return TestClient(app)


def test_response_has_exactly_contract_keys_plus_warnings(client):
    d = client.get(f"/api/route/{ASSET}?from=26.1,44.43").json()
    assert set(d) - {"warnings"} == CONTRACT_KEYS
    assert d["router"] in ("osrm", "straight_line")
    lon, lat = d["access_point"]["coordinates"]
    assert d["nav_url"] == f"https://www.google.com/maps/dir/?api=1&destination={lat},{lon}"
    assert d["street_view_url"].startswith("https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=")


def test_offline_with_warm_cache_serves_osrm_without_network(client, net, monkeypatch):
    net.overpass = httpx.Response(
        200,
        json={
            "elements": [
                {
                    "type": "way",
                    "id": 1,
                    "tags": {"highway": "residential"},
                    "geometry": [{"lat": 44.4312, "lon": 26.100}, {"lat": 44.4312, "lon": 26.105}],
                }
            ]
        },
    )
    warm = client.get(f"/api/route/{ASSET}?from=26.1,44.43").json()
    assert warm["router"] == "osrm"
    n = len(net.calls)
    roads.clear_memo()
    monkeypatch.setenv("ROUTING_OFFLINE", "1")
    d = client.get(f"/api/route/{ASSET}?from=26.1,44.43").json()
    assert len(net.calls) == n
    assert d["router"] == "osrm" and d["warnings"] == []
    assert d["access_point"] == warm["access_point"]


@pytest.mark.parametrize(
    "resp",
    [
        httpx.Response(200, json={"code": "NoRoute", "routes": []}),
        httpx.Response(200, text="<html>not json</html>"),
        httpx.Response(429, text="slow down"),
    ],
)
def test_osrm_bad_answers_fall_back_and_are_not_cached(net, resp):
    net.osrm = lambda req: resp
    out, warnings = osrm.route((26.1, 44.43), (26.1026, 44.431))
    assert out["router"] == "straight_line" and out["duration_s"] is None and warnings
    assert not list(routing.cache_dir().glob("osrm_*.json"))
    net.osrm = Net().osrm
    out, _ = osrm.route((26.1, 44.43), (26.1026, 44.431))
    assert out["router"] == "osrm"  # a later success is not masked by the failure


def test_osrm_timeout_falls_back(net):
    def boom(req):
        raise httpx.ConnectTimeout("t", request=req)

    net.osrm = boom
    out, warnings = osrm.route((26.1, 44.43), (26.1026, 44.431))
    assert out["router"] == "straight_line" and "ConnectTimeout" in warnings[0]


def test_corrupt_cache_file_is_a_miss(net):
    p = routing.key("osrm", [[26.1, 44.43], [26.1026, 44.431]])
    p.write_text("{broken", encoding="utf-8")
    out, _ = osrm.route((26.1, 44.43), (26.1026, 44.431))
    assert out["router"] == "osrm"
    assert json.loads(p.read_text())["router"] == "osrm"


def test_only_non_drivable_roads_falls_back_to_any_highway():
    ways = [{"id": 1, "highway": "footway", "coords": [[26.100, 44.4312], [26.105, 44.4312]]}]
    lon, lat, d = access.nearest_access(26.1026, 44.431, ways)
    assert lat == pytest.approx(44.4312, abs=1e-6) and 20 < d < 25


def test_no_roads_returns_none():
    assert access.nearest_access(26.1, 44.43, []) is None


def test_motorway_skipped_when_drivable_exists():
    ways = [
        {"id": 1, "highway": "motorway", "coords": [[26.100, 44.43105], [26.105, 44.43105]]},
        {"id": 2, "highway": "service", "coords": [[26.100, 44.4320], [26.105, 44.4320]]},
    ]
    _, lat, _ = access.nearest_access(26.1026, 44.431, ways)
    assert lat == pytest.approx(44.4320, abs=1e-6)


def test_overpass_timeout_remark_is_not_cached(net):
    net.overpass = httpx.Response(200, json={"remark": "runtime error: Query timed out", "elements": []})
    bbox = roads.tile_bbox(26.1026, 44.431)
    roads.load_roads(bbox)
    assert not list(routing.cache_dir().glob("roads_*.json"))


def test_concurrent_osrm_calls_are_spaced(net, monkeypatch):
    monkeypatch.setattr(osrm, "_sleep", time.sleep)
    monkeypatch.setattr(osrm, "MIN_INTERVAL_S", 0.2)
    ts = [
        threading.Thread(target=osrm.route, args=((26.1, 44.43), (26.1 + i / 1000, 44.431))) for i in range(4)
    ]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(net.times) == 4
    gaps = [b - a for a, b in zip(net.times, net.times[1:], strict=False)]
    assert min(gaps) >= 0.19, gaps


def test_pt_itself_defaults_to_area_centre(client, net):
    net.osrm = lambda req: httpx.Response(503)  # straight line: route starts at the real start
    from gridtrust.api.config import area

    minx, miny, maxx, maxy = area()["bbox"]
    d = client.get("/api/route/N-PT-0012").json()
    s = d["route"]["coordinates"][0]
    assert s == pytest.approx([(minx + maxx) / 2, (miny + maxy) / 2], abs=1e-5)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_e2e_uvicorn_offline(tmp_path):
    """REAL: real server process, real HTTP, real network model; offline so no outside calls."""
    port = _free_port()
    env = dict(
        os.environ,
        ROUTING_OFFLINE="1",
        ROUTING_CACHE_DIR=str(tmp_path),
        NETWORK_DIR="data/fixtures/mini",
        HTTPS_PROXY="http://127.0.0.1:9",
        HTTP_PROXY="http://127.0.0.1:9",
    )
    p = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "gridtrust.main:app", "--port", str(port)],
        cwd=BACKEND,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        base = f"http://127.0.0.1:{port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(f"{base}/api/config", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        with urllib.request.urlopen(f"{base}/api/route/{ASSET}?from=26.1,44.43", timeout=10) as r:
            d = json.loads(r.read())
        assert set(d) - {"warnings"} == CONTRACT_KEYS
        assert d["router"] == "straight_line" and d["duration_s"] is None
        with urllib.request.urlopen(f"{base}/api/route/E-0100", timeout=10) as r:
            assert json.loads(r.read())["asset_id"] == "E-0100"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(f"{base}/api/route/NOPE", timeout=10)
        assert e.value.code == 404
        assert list(tmp_path.iterdir()) == []  # offline writes nothing
    finally:
        p.terminate()
        p.wait(10)


@pytest.mark.skipif(
    os.environ.get("GRIDTRUST_LIVE") != "1", reason="set GRIDTRUST_LIVE=1 for one real OSRM call"
)
def test_live_osrm(monkeypatch, tmp_path):
    monkeypatch.setenv("ROUTING_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("ROUTING_OFFLINE", raising=False)
    out, warnings = osrm.route((26.0990, 44.4270), (26.10228, 44.43062))
    assert out["router"] == "osrm", warnings
    assert out["distance_m"] > 0 and out["duration_s"] > 0
