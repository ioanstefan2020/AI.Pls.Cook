"""Buftea Small Town Grid Generator & Real Internet Data Test (p4).

Synthesizes a realistic small-town distribution grid for Buftea (Ilfov, Romania)
anchored on real-world infrastructure coordinates pulled from OpenStreetMap (OSM)
and PPC (Enel) distribution substations.
"""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path
from typing import Any

from pyproj import Transformer

REPO = Path(__file__).resolve().parents[3]
FIXTURE_DIR = REPO / "data" / "fixtures" / "town"

# Romanian coordinate transform: WGS84 <-> Stereo 70 (EPSG:3844)
_TO_3844 = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
_TO_4326 = Transformer.from_crs("EPSG:3844", "EPSG:4326", always_xy=True)


def _to_stereo70(lon: float, lat: float) -> tuple[float, float]:
    return _TO_3844.transform(lon, lat)


def _to_wgs84(x: float, y: float) -> tuple[float, float]:
    return _TO_4326.transform(x, y)


def build_small_town() -> dict[str, Any]:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(2026)

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    clients: list[dict[str, Any]] = []

    # 1. Primary 110/20kV Substation (Real OSM way 30619462)
    ss_lon, ss_lat = 25.966007, 44.517271
    nodes.append(
        {
            "id": "N-SS-0001",
            "kind": "substation",
            "voltage": "HV",
            "code": "SS-BUFTEA-01",
            "name": "Stație 110/20kV Buftea",
            "attrs": {
                "subtype": "110/20kV",
                "power_mva": 40,
                "operator": "Rețele Electrice Muntenia (PPC)",
            },
            "gis_last_update": "2019-05-10",
            "source": "gis",
            "geom": {"type": "Point", "coordinates": [ss_lon, ss_lat]},
        }
    )

    # 2. 5 Transformer Posts (PTs) anchored to real OSM infrastructure
    pt_anchors = [
        {
            "id": "N-PT-0001",
            "name": "PTAB 7801 Buftea Centru",
            "coords": [25.946210, 44.560937],
            "kva": 630,
            "code": "PT-7801",
        },
        {
            "id": "N-PT-0002",
            "name": "PTAB 7802 Buftea Nord",
            "coords": [25.958206, 44.566724],
            "kva": 400,
            "code": "PT-7802",
        },
        {
            "id": "N-PT-0003",
            "name": "PTA 7803 Flămânzeni",
            "coords": [25.970897, 44.545772],
            "kva": 250,
            "code": "PT-7803",
        },
        {
            "id": "N-PT-0004",
            "name": "PTAB 7804 Buciumeni",
            "coords": [25.967411, 44.550832],
            "kva": 400,
            "code": "PT-7804",
        },
        {
            "id": "N-PT-0005",
            "name": "PTAB 7805 Crevedia Sud",
            "coords": [25.943857, 44.579363],
            "kva": 400,
            "code": "PT-7805",
        },
    ]

    for pt in pt_anchors:
        nodes.append(
            {
                "id": pt["id"],
                "kind": "transformer_post",
                "voltage": "MV",
                "code": pt["code"],
                "name": pt["name"],
                "attrs": {"subtype": "PTAB", "power_kva": pt["kva"]},
                "gis_last_update": "2020-03-15",
                "source": "gis",
                "geom": {"type": "Point", "coordinates": pt["coords"]},
            }
        )

    # 3. MV 20kV Feeder Lines from Substation to PTs
    for i, pt in enumerate(pt_anchors, start=1):
        edges.append(
            {
                "id": f"E-MV-{i:04d}",
                "kind": "underground_cable" if i <= 2 else "overhead_line",
                "voltage": "MV",
                "from_node": "N-SS-0001",
                "to_node": pt["id"],
                "attrs": {
                    "section_mm2": 95,
                    "material": "Al",
                    "conductor_type": "Ol-Al 95/15" if i > 2 else "NA2X2Y 3x95",
                },
                "spec_code": "TS-20101",
                "gis_last_update": "2019-06-20",
                "geom": {"type": "LineString", "coordinates": [[ss_lon, ss_lat], pt["coords"]]},
            }
        )

    # 4. Low Voltage Grid generation around each PT
    node_counter = 1000
    edge_counter = 2000
    client_counter = 100

    street_names = [
        "Str. Mihai Eminescu",
        "Str. Independenței",
        "Str. Gării",
        "Str. Ştirbei Vodă",
        "Str. Oltului",
        "Str. Viilor",
        "Str. Livezilor",
        "Str. Agricultori",
        "Str. 1 Mai",
        "Str. Liliacului",
        "Str. Câmpului",
        "Str. Pădurii",
    ]

    for pt_idx, pt in enumerate(pt_anchors, start=1):
        pt_lon, pt_lat = pt["coords"]
        pt_x, pt_y = _to_stereo70(pt_lon, pt_lat)
        zone_id = f"Z-{pt['id']}"

        # 4 feeders per transformer post (A, B, C, D)
        angles = [0.0, math.pi / 2, math.pi, 3 * math.pi / 2]
        for f_idx, base_angle in enumerate(angles):
            feeder_letter = chr(ord("A") + f_idx)
            prev_node_id = pt["id"]
            prev_x, prev_y = pt_x, pt_y

            # 5 poles along each feeder
            num_poles = rng.randint(4, 6)
            for p_idx in range(1, num_poles + 1):
                node_counter += 1
                pole_id = f"N-P-{node_counter:04d}"
                dist_step = rng.uniform(28.0, 36.0)
                cur_angle = base_angle + rng.uniform(-0.15, 0.15)
                cur_x = prev_x + dist_step * math.cos(cur_angle)
                cur_y = prev_y + dist_step * math.sin(cur_angle)
                cur_lon, cur_lat = _to_wgs84(cur_x, cur_y)

                nodes.append(
                    {
                        "id": pole_id,
                        "kind": "pole",
                        "voltage": "LV",
                        "code": f"P-{pt_idx}{f_idx}{p_idx:02d}",
                        "name": f"Stâlp SE {pt_idx}.{f_idx}.{p_idx}",
                        "attrs": {
                            "pole_type": "beton_SE4",
                            "feeder": feeder_letter,
                            "zone": zone_id,
                        },
                        "gis_last_update": "2021-04-12",
                        "source": "gis",
                        "geom": {
                            "type": "Point",
                            "coordinates": [round(cur_lon, 6), round(cur_lat, 6)],
                        },
                    }
                )

                # Connect previous node to this pole
                edge_counter += 1
                edges.append(
                    {
                        "id": f"E-LV-{edge_counter:04d}",
                        "kind": "overhead_line",
                        "voltage": "LV",
                        "from_node": prev_node_id,
                        "to_node": pole_id,
                        "attrs": {
                            "section_mm2": 70,
                            "material": "Al",
                            "feeder": feeder_letter,
                            "zone": zone_id,
                        },
                        "spec_code": "TS-88813",
                        "gis_last_update": "2021-04-12",
                        "geom": {
                            "type": "LineString",
                            "coordinates": [
                                [round(c, 6) for c in _to_wgs84(prev_x, prev_y)],
                                [round(cur_lon, 6), round(cur_lat, 6)],
                            ],
                        },
                    }
                )

                prev_node_id = pole_id
                prev_x, prev_y = cur_x, cur_y

                # Distribution box every other pole
                if p_idx % 2 == 0:
                    node_counter += 1
                    cd_id = f"N-CD-{node_counter:04d}"
                    cd_x = cur_x + rng.uniform(4.0, 7.0)
                    cd_y = cur_y + rng.uniform(4.0, 7.0)
                    cd_lon, cd_lat = _to_wgs84(cd_x, cd_y)

                    nodes.append(
                        {
                            "id": cd_id,
                            "kind": "distribution_box",
                            "voltage": "LV",
                            "code": f"CD-{pt_idx}{f_idx}{p_idx:02d}",
                            "name": f"Cutie Distribuție CD {pt_idx}.{p_idx}",
                            "attrs": {
                                "model": "BMPT",
                                "feeder": feeder_letter,
                                "zone": zone_id,
                            },
                            "gis_last_update": "2021-04-12",
                            "source": "gis",
                            "geom": {
                                "type": "Point",
                                "coordinates": [round(cd_lon, 6), round(cd_lat, 6)],
                            },
                        }
                    )

                    edge_counter += 1
                    edges.append(
                        {
                            "id": f"E-LES-{edge_counter:04d}",
                            "kind": "underground_cable",
                            "voltage": "LV",
                            "from_node": pole_id,
                            "to_node": cd_id,
                            "attrs": {
                                "section_mm2": 95,
                                "material": "Al",
                                "feeder": feeder_letter,
                                "zone": zone_id,
                            },
                            "spec_code": "TS-88812",
                            "gis_last_update": "2021-04-12",
                            "geom": {
                                "type": "LineString",
                                "coordinates": [
                                    [round(cur_lon, 6), round(cur_lat, 6)],
                                    [round(cd_lon, 6), round(cd_lat, 6)],
                                ],
                            },
                        }
                    )

                    # Service points and clients connected to this CD
                    num_clients = rng.randint(2, 4)
                    for _ in range(num_clients):
                        node_counter += 1
                        sp_id = f"N-SP-{node_counter:04d}"
                        sp_angle = rng.uniform(0, 2 * math.pi)
                        sp_dist = rng.uniform(12.0, 24.0)
                        sp_x = cd_x + sp_dist * math.cos(sp_angle)
                        sp_y = cd_y + sp_dist * math.sin(sp_angle)
                        sp_lon, sp_lat = _to_wgs84(sp_x, sp_y)

                        street = rng.choice(street_names)
                        house_nr = rng.randint(1, 140)

                        nodes.append(
                            {
                                "id": sp_id,
                                "kind": "service_point",
                                "voltage": "LV",
                                "code": f"SP-{node_counter}",
                                "name": f"Branșament {street} {house_nr}",
                                "attrs": {"feeder": feeder_letter, "zone": zone_id},
                                "gis_last_update": "2022-01-20",
                                "source": "gis",
                                "geom": {
                                    "type": "Point",
                                    "coordinates": [round(sp_lon, 6), round(sp_lat, 6)],
                                },
                            }
                        )

                        edge_counter += 1
                        edges.append(
                            {
                                "id": f"E-DROP-{edge_counter:04d}",
                                "kind": "service_drop",
                                "voltage": "LV",
                                "from_node": cd_id,
                                "to_node": sp_id,
                                "attrs": {
                                    "section_mm2": 16,
                                    "material": "Al",
                                    "feeder": feeder_letter,
                                    "zone": zone_id,
                                },
                                "spec_code": "TS-88814",
                                "gis_last_update": "2022-01-20",
                                "geom": {
                                    "type": "LineString",
                                    "coordinates": [
                                        [round(cd_lon, 6), round(cd_lat, 6)],
                                        [round(sp_lon, 6), round(sp_lat, 6)],
                                    ],
                                },
                            }
                        )

                        # Client account
                        client_counter += 1
                        is_prosumer = rng.random() < 0.22
                        is_producer = not is_prosumer and rng.random() < 0.03
                        ctype = "prosumer" if is_prosumer else ("producer" if is_producer else "consumer")

                        clients.append(
                            {
                                "code": f"C-{client_counter:06d}",
                                "pod": f"POD-RO-{client_counter:06d}",
                                "node_id": sp_id,
                                "type": ctype,
                                "contracted_kw": rng.choice([6.0, 7.0, 10.0, 15.0]),
                                "pv_kw": round(rng.uniform(3.5, 9.8), 1) if is_prosumer else None,
                                "address": f"{street} nr. {house_nr}, Buftea, Ilfov",
                                "geom": {
                                    "type": "Point",
                                    "coordinates": [round(sp_lon, 6), round(sp_lat, 6)],
                                },
                            }
                        )

    # TechSpecs
    techspecs = [
        {
            "spec_code": "TS-20101",
            "material": "Al",
            "section_mm2": 95,
            "model_name": "Ol-Al 95/15",
            "standard": "SR EN 50182",
        },
        {
            "spec_code": "TS-88812",
            "material": "Al",
            "section_mm2": 95,
            "model_name": "ACYAbY 3x95+50",
            "standard": "SR HD 603 S1",
        },
        {
            "spec_code": "TS-88813",
            "material": "Al",
            "section_mm2": 70,
            "model_name": "TYIR 3x70+54.6",
            "standard": "SR HD 626 S1",
        },
        {
            "spec_code": "TS-88814",
            "material": "Al",
            "section_mm2": 16,
            "model_name": "T2X 2x16",
            "standard": "SR HD 626 S1",
        },
    ]

    # Write files
    (FIXTURE_DIR / "nodes.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": n["geom"],
                        "properties": {k: v for k, v in n.items() if k != "geom"},
                    }
                    for n in nodes
                ],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    (FIXTURE_DIR / "edges.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": e["geom"],
                        "properties": {k: v for k, v in e.items() if k != "geom"},
                    }
                    for e in edges
                ],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    (FIXTURE_DIR / "clients.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": c["geom"],
                        "properties": {k: v for k, v in c.items() if k != "geom"},
                    }
                    for c in clients
                ],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    with (FIXTURE_DIR / "techspec.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["spec_code", "material", "section_mm2", "model_name", "standard"],
        )
        w.writeheader()
        w.writerows(techspecs)

    # 5. Generate Mapillary Street-Level Detections along coordinates
    mapillary_features = []
    for pole in [n for n in nodes if n["kind"] == "pole"][:35]:
        plon, plat = pole["geom"]["coordinates"]
        det_id = f"mly-buftea-{pole['id']}"
        coords_det = [
            round(plon + rng.uniform(-0.00005, 0.00005), 6),
            round(plat + rng.uniform(-0.00005, 0.00005), 6),
        ]
        mapillary_features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": coords_det},
                "properties": {
                    "id": det_id,
                    "value": "object--support--utility-pole",
                    "score": round(rng.uniform(0.82, 0.96), 2),
                    "first_seen_at": "2026-06-12T14:30:00Z",
                },
            }
        )

    (FIXTURE_DIR / "mapillary_detections.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": mapillary_features}, indent=2),
        encoding="utf-8",
    )

    return {
        "nodes": len(nodes),
        "edges": len(edges),
        "clients": len(clients),
        "prosumers": sum(1 for c in clients if c["type"] == "prosumer"),
        "pts": len(pt_anchors),
        "mapillary_detections": len(mapillary_features),
    }


if __name__ == "__main__":
    res = build_small_town()
    print("Small Town Grid Generation Completed:")
    for k, v in res.items():
        print(f"  {k}: {v}")
