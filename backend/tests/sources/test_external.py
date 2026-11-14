"""R-041 OSM power features and Mapillary utility-pole detections become observations with licence."""

from pathlib import Path

import yaml

from gridtrust.sources.external.mapillary import MAPILLARY_LICENCE, MapillaryAdapter
from gridtrust.sources.external.osm import OSM_LICENCE, OSMAdapter
from gridtrust.sources.models import Observation


def test_r041_osm_power_features_adapter():
    adapter = OSMAdapter()
    assert adapter.source.id == "osm"
    assert adapter.source.synthetic is False
    assert adapter.source.prior == 0.55
    assert adapter.source.position_sigma_m == 10.0

    overpass_mock = {
        "elements": [
            {
                "type": "node",
                "id": 1234567,
                "lat": 44.4308,
                "lon": 26.1025,
                "tags": {"power": "pole", "material": "concrete", "check_date": "2026-06-01"},
            },
            {
                "type": "node",
                "id": 7654321,
                "lat": 44.4305,
                "lon": 26.1021,
                "tags": {"power": "transformer", "check_date": "2026-06-01"},
            },
        ]
    }

    obs_list = adapter.parse_overpass_json(overpass_mock)
    assert len(obs_list) == 2

    for obs in obs_list:
        assert isinstance(obs, Observation)
        assert obs.source_id == "osm"
        assert obs.claim == "exists"
        assert obs.geom is not None
        # Must note licence
        assert OSM_LICENCE in obs.raw_ref.snippet
        assert obs.value["licence"] == OSM_LICENCE


def test_r041_mapillary_detections_adapter():
    adapter = MapillaryAdapter()
    assert adapter.source.id == "mapillary"
    assert adapter.source.synthetic is True
    assert adapter.source.prior == 0.60
    assert adapter.source.position_sigma_m == 8.0

    geojson_mock = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [26.1025, 44.4308]},
                "properties": {
                    "id": "det_987654321",
                    "value": "object--support--utility-pole",
                    "score": 0.91,
                    "first_seen_at": "2026-07-20T14:30:00Z",
                },
            }
        ],
    }

    obs_list = adapter.parse_detections_geojson(geojson_mock)
    assert len(obs_list) == 1

    obs = obs_list[0]
    assert isinstance(obs, Observation)
    assert obs.source_id == "mapillary"
    assert obs.extractor_confidence == 0.91
    # Must note licence
    assert MAPILLARY_LICENCE in obs.raw_ref.snippet
    assert obs.value["licence"] == MAPILLARY_LICENCE


def test_r041_read_fixture_files():
    repo_root = Path(__file__).resolve().parents[3]
    sources_cfg_path = repo_root / "config" / "sources.yaml"
    cfg = yaml.safe_load(sources_cfg_path.read_text(encoding="utf-8"))
    registered_ids = {s["id"] for s in cfg.get("sources", [])}

    assert "osm" in registered_ids
    assert "mapillary" in registered_ids

    # 1. OSM fixture
    osm_path = repo_root / "data" / "fixtures" / "mini" / "osm_overpass.json"
    osm_adapter = OSMAdapter()
    osm_obs = list(osm_adapter.read(str(osm_path)))
    assert len(osm_obs) == 3
    for obs in osm_obs:
        assert obs.source_id in registered_ids
        assert obs.raw_ref is not None
        assert OSM_LICENCE in obs.raw_ref.snippet
        assert obs.geom is not None

    # 2. Mapillary fixture
    map_path = repo_root / "data" / "fixtures" / "mini" / "mapillary_detections.geojson"
    map_adapter = MapillaryAdapter()
    map_obs = list(map_adapter.read(str(map_path)))
    assert len(map_obs) == 2
    for obs in map_obs:
        assert obs.source_id in registered_ids
        assert obs.raw_ref is not None
        assert MAPILLARY_LICENCE in obs.raw_ref.snippet
        assert obs.geom is not None
