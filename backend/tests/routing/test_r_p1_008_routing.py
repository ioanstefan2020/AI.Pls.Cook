"""R-p1-008 / T-53: route from a start point to the nearest road access point of an asset.

All offline: Overpass and OSRM are faked with httpx.MockTransport; the cache dir is a tmp dir.
"""

import httpx
import pytest
from fastapi.testclient import TestClient

from gridtrust import routing
from gridtrust.main import app
from gridtrust.network.store import get_network, reload_network
from gridtrust.routing import access, osrm, roads

ASSET = "N-CD-0031"  # distribution box at 26.1026, 44.431 in the fixture town
ROAD_LAT = 44.4312  # residential road ~22 m north of the asset
FOOT_LAT = 44.43105  # footway ~5.5 m north: closer, but not drivable

OVERPASS = {
    "elements": [
        {
            "type": "way",
            "id": 1,
            "tags": {"highway": "residential"},
            "geometry": [{"lat": ROAD_LAT, "lon": 26.100}, {"lat": ROAD_LAT, "lon": 26.105}],
        },
        {
            "type": "way",
            "id": 2,
            "tags": {"highway": "footway"},
            "geometry": [{"lat": FOOT_LAT, "lon": 26.100}, {"lat": FOOT_LAT, "lon": 26.105}],
        },
        {
            "type": "way",
            "id": 3,
            "tags": {"highway": "tertiary"},
            "geometry": [{"lat": 44.4340, "lon": 26.100}, {"lat": 44.4340, "lon": 26.105}],
        },
    ]
}


def _osrm_ok(request: httpx.Request) -> dict:
    a, b = request.url.path.rsplit("/", 1)[1].split(";")
    pa = [float(v) for v in a.split(",")]
    pb = [float(v) for v in b.split(",")]
    return {
        "code": "Ok",
        "routes": [
            {
                "geometry": {"type": "LineString", "coordinates": [pa, pb]},
                "distance": 512.04,
                "duration": 95.4,
            }
        ],
    }


class Fake:
    def __init__(self, osrm_fails: bool = False) -> None:
        self.calls: list[str] = []
        self.osrm_fails = osrm_fails

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.host)
        if "overpass" in request.url.host:
            return httpx.Response(200, json=OVERPASS)
        if self.osrm_fails:
            return httpx.Response(503, text="down")
        return httpx.Response(200, json=_osrm_ok(request))


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setenv("NETWORK_DIR", "data/fixtures/mini")
    monkeypatch.setenv("ROUTING_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("ROUTING_OFFLINE", raising=False)
    reload_network()
    f = Fake()
    monkeypatch.setattr(routing, "_transport", httpx.MockTransport(f))
    sleeps: list[float] = []
    monkeypatch.setattr(osrm, "_sleep", sleeps.append)
    monkeypatch.setattr(osrm, "_last_call", 0.0)
    roads.clear_memo()
    f.sleeps = sleeps
    yield f
    roads.clear_memo()
    monkeypatch.delenv("NETWORK_DIR")
    reload_network()


@pytest.fixture
def client(fake):
    return TestClient(app)


def test_access_point_is_nearest_point_on_drivable_road(fake):
    bbox = roads.tile_bbox(26.1026, 44.431)
    ways, warnings = roads.load_roads(bbox)
    assert warnings == []
    lon, lat, dist = access.nearest_access(26.1026, 44.431, ways)
    assert lon == pytest.approx(26.1026, abs=1e-6)
    assert lat == pytest.approx(ROAD_LAT, abs=1e-6)  # on the residential road, not the closer footway
    assert 20 < dist < 25


def test_tile_bbox_contains_point_with_margin():
    minx, miny, maxx, maxy = roads.tile_bbox(26.0651, 44.2807)
    assert minx < 26.0651 - 0.003 and maxx > 26.0651 + 0.003
    assert miny < 44.2807 - 0.003 and maxy > 44.2807 + 0.003


def test_osrm_success(client, fake):
    r = client.get(f"/api/route/{ASSET}?from=26.1000,44.4300")
    assert r.status_code == 200
    d = r.json()
    assert d["asset_id"] == ASSET
    assert d["router"] == "osrm"
    assert d["distance_m"] == 512.0 and d["duration_s"] == 95
    assert d["route"]["type"] == "LineString"
    assert d["route"]["coordinates"][0] == [26.1, 44.43]
    ap = d["access_point"]
    assert ap["type"] == "Point"
    assert ap["coordinates"][1] == pytest.approx(ROAD_LAT, abs=1e-6)
    assert 20 < d["access_distance_m"] < 25
    lon, lat = ap["coordinates"]
    assert d["nav_url"] == f"https://www.google.com/maps/dir/?api=1&destination={lat},{lon}"
    sv = d["street_view_url"]
    assert sv.startswith(
        "https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=44.431,26.1026&heading="
    )
    assert int(sv.rsplit("=", 1)[1]) == 180  # access point is due north: look south at the asset
    assert d["warnings"] == []


def test_osrm_failure_falls_back_to_straight_line(client, fake):
    fake.osrm_fails = True
    d = client.get(f"/api/route/{ASSET}?from=26.1000,44.4300").json()
    assert d["router"] == "straight_line"
    assert d["duration_s"] is None
    assert d["route"]["coordinates"][0] == [26.1, 44.43]
    assert d["route"]["coordinates"][-1] == d["access_point"]["coordinates"]
    assert 200 < d["distance_m"] < 300  # haversine 26.1,44.43 -> 26.1026,44.4312


def test_cache_hit_makes_no_second_http_call(client, fake):
    client.get(f"/api/route/{ASSET}?from=26.1000,44.4300")
    n = len(fake.calls)
    assert fake.calls.count("overpass-api.de") == 1 and fake.calls.count("router.project-osrm.org") == 1
    roads.clear_memo()  # force the disk cache, not just the in-process memo
    d = client.get(f"/api/route/{ASSET}?from=26.1000,44.4300").json()
    assert len(fake.calls) == n
    assert d["router"] == "osrm"


def test_offline_uses_cache_or_fallback(client, fake, monkeypatch):
    monkeypatch.setenv("ROUTING_OFFLINE", "1")
    d = client.get(f"/api/route/{ASSET}?from=26.1000,44.4300").json()
    assert fake.calls == []
    assert d["router"] == "straight_line"
    assert d["access_distance_m"] == 0  # no roads: the asset itself
    assert d["access_point"]["coordinates"] == [26.1026, 44.431]
    assert d["warnings"]


def test_rate_limit_spacing(fake, monkeypatch):
    t = [100.0]
    monkeypatch.setattr(osrm, "_clock", lambda: t[0])
    osrm.route((26.1, 44.43), (26.101, 44.431))
    t[0] = 100.3
    osrm.route((26.1, 44.43), (26.102, 44.432))
    assert fake.sleeps == [pytest.approx(0.7)]


def test_default_start_is_feeding_pt(client, fake):
    net = get_network()
    pt = net.get(net.zone_of(ASSET).removeprefix("Z-"))
    d = client.get(f"/api/route/{ASSET}").json()
    assert d["route"]["coordinates"][0] == [round(c, 6) for c in pt.geom["coordinates"][:2]]


def test_edge_asset_uses_midpoint(client, fake):
    d = client.get("/api/route/E-0100?from=26.1000,44.4300").json()
    assert d["asset_id"] == "E-0100"
    assert "viewpoint=44.42925,26.10105&" in d["street_view_url"]


def test_unknown_asset_404(client):
    assert client.get("/api/route/NOPE-1?from=26.1,44.43").status_code == 404


@pytest.mark.parametrize("bad", ["abc", "26.1", "26.1,44.4,3", "200,44", "26.1,nan"])
def test_bad_from_400(client, bad):
    assert client.get(f"/api/route/{ASSET}", params={"from": bad}).status_code == 400


def test_overpass_failure_backs_off(fake, monkeypatch):
    def down(request: httpx.Request) -> httpx.Response:
        fake.calls.append(request.url.host)
        return httpx.Response(502, text="at capacity")

    monkeypatch.setattr(routing, "_transport", httpx.MockTransport(down))
    bbox = roads.tile_bbox(26.1026, 44.431)
    ways, warnings = roads.load_roads(bbox)
    assert ways == [] and "Overpass failed" in warnings[0]
    ways, warnings = roads.load_roads(bbox)
    assert ways == [] and warnings and len(fake.calls) == 1  # no second call within RETRY_AFTER_S


def test_prefetch_tiles_cover_network_and_area():
    """R-p1-008: `make roads` prefetch covers every asset tile plus the demo area."""
    from gridtrust.routing import prefetch, roads

    ts = prefetch.tiles()
    assert ts and len(ts) == len(set(ts))
    assert roads.tile_bbox(26.0651, 44.2807) in ts  # depot / PTAB 7812
