"""Mini town fixture generator and data builder (T-04, R-028).

Generates a realistic Romanian grid slice ("Mini town") adhering to contracts/network.py:
- 1 MV Substation (Statie 110/20kV Obor)
- 1 MV Feeder connecting 3 PTs (transformer posts: PT 1234, PT 1235, PT 1236)
- 60 poles (P-0101..P-0120 in Zone 1, P-0201..P-0220 in Zone 2, P-0301..P-0320 in Zone 3)
- Distribution boxes (CD), branch boxes (CR), and service points (SP)
- LEA (overhead_line) and LES (underground_cable)
- 40 clients (32 consumers, 8 prosumers with PV generation)
- Technical specifications (techspec.csv)
- Romanian field documents (WO-2291, WO-2292, ATR-1044, PIF-1044)
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def _round_coord(val: float) -> float:
    return round(val, 6)


def build_mini_town() -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    clients: list[dict[str, Any]] = []
    techspecs: list[dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # 1. Substation and 3 PTs (MV)
    # -------------------------------------------------------------------------
    nodes.append(
        {
            "id": "N-SS-0001",
            "kind": "substation",
            "voltage": "HV",
            "code": "SS-01",
            "name": "Statie 110/20kV Obor",
            "attrs": {"subtype": "110/20kV", "power_mva": 40},
            "gis_last_update": "2020-01-15",
            "source": "gis",
            "geom": {"type": "Point", "coordinates": [26.1000, 44.4280]},
        }
    )

    pts = [
        {
            "id": "N-PT-0012",
            "kind": "transformer_post",
            "voltage": "MV",
            "code": "41-1234",
            "name": "PT 1234 Str. Florilor",
            "attrs": {"subtype": "PTAB", "power_kva": 400},
            "gis_last_update": "2019-03-11",
            "source": "gis",
            "geom": {"type": "Point", "coordinates": [26.1021, 44.4305]},
        },
        {
            "id": "N-PT-0013",
            "kind": "transformer_post",
            "voltage": "MV",
            "code": "41-1235",
            "name": "PT 1235 Str. Teilor",
            "attrs": {"subtype": "PTAB", "power_kva": 630},
            "gis_last_update": "2021-05-19",
            "source": "gis",
            "geom": {"type": "Point", "coordinates": [26.1040, 44.4311]},
        },
        {
            "id": "N-PT-0014",
            "kind": "transformer_post",
            "voltage": "MV",
            "code": "41-1236",
            "name": "PT 1236 Str. Morii",
            "attrs": {"subtype": "PTS", "power_kva": 250},
            "gis_last_update": "2020-08-14",
            "source": "gis",
            "geom": {"type": "Point", "coordinates": [26.1070, 44.4335]},
        },
    ]
    nodes.extend(pts)

    # MV Edges connecting SS to PTs
    edges.append(
        {
            "id": "E-0100",
            "kind": "overhead_line",
            "voltage": "MV",
            "from_node": "N-SS-0001",
            "to_node": "N-PT-0012",
            "geom": {
                "type": "LineString",
                "coordinates": [[26.1000, 44.4280], [26.1021, 44.4305]],
            },
            "attrs": {"section_mm2": 95, "material": "Al", "conductor_type": "Ol-Al"},
            "spec_code": "TS-20101",
            "gis_last_update": "2018-06-12",
        }
    )

    edges.append(
        {
            "id": "E-0101",
            "kind": "underground_cable",
            "voltage": "MV",
            "from_node": "N-PT-0012",
            "to_node": "N-PT-0013",
            "geom": {
                "type": "LineString",
                "coordinates": [[26.1021, 44.4305], [26.1040, 44.4311]],
            },
            "attrs": {"section_mm2": 150, "material": "Al", "conductor_type": "NA2XSY"},
            "spec_code": "TS-20102",
            "gis_last_update": "2019-04-10",
        }
    )

    edges.append(
        {
            "id": "E-0102",
            "kind": "overhead_line",
            "voltage": "MV",
            "from_node": "N-PT-0013",
            "to_node": "N-PT-0014",
            "geom": {
                "type": "LineString",
                "coordinates": [[26.1040, 44.4311], [26.1070, 44.4335]],
            },
            "attrs": {"section_mm2": 95, "material": "Al", "conductor_type": "Ol-Al"},
            "spec_code": "TS-20101",
            "gis_last_update": "2020-08-14",
        }
    )

    # Techspecs for MV lines
    techspecs.append(
        {
            "spec_code": "TS-20101",
            "material": "Al",
            "length_m": 350.0,
            "section_mm2": 95.0,
            "updated_at": "2018-06-12",
        }
    )
    techspecs.append(
        {
            "spec_code": "TS-20102",
            "material": "Al",
            "length_m": 180.0,
            "section_mm2": 150.0,
            "updated_at": "2019-04-10",
        }
    )
    techspecs.append(
        {
            "spec_code": "TS-88812",
            "material": "Al",
            "length_m": 96.4,
            "section_mm2": 150.0,
            "updated_at": "2021-06-01",
        }
    )
    techspecs.append(
        {
            "spec_code": "TS-44101",
            "material": "Al",
            "length_m": 32.0,
            "section_mm2": 25.0,
            "updated_at": "2022-04-10",
        }
    )
    techspecs.append(
        {
            "spec_code": "TS-50001",
            "material": "Al",
            "length_m": 40.0,
            "section_mm2": 50.0,
            "updated_at": "2019-03-11",
        }
    )
    techspecs.append(
        {
            "spec_code": "TS-50002",
            "material": "Al",
            "length_m": 35.0,
            "section_mm2": 70.0,
            "updated_at": "2020-05-15",
        }
    )
    techspecs.append(
        {
            "spec_code": "TS-16001",
            "material": "Al",
            "length_m": 25.0,
            "section_mm2": 16.0,
            "updated_at": "2021-02-20",
        }
    )
    techspecs.append(
        {
            "spec_code": "TS-25001",
            "material": "Cu",
            "length_m": 25.0,
            "section_mm2": 25.0,
            "updated_at": "2022-01-15",
        }
    )

    # -------------------------------------------------------------------------
    # Helper for generating Zones 1, 2, 3
    # -------------------------------------------------------------------------
    # Zone 1: PT 1234 (Base lon 26.1021, lat 44.4305)
    # Zone 2: PT 1235 (Base lon 26.1040, lat 44.4311)
    # Zone 3: PT 1236 (Base lon 26.1070, lat 44.4335)

    zones_cfg = [
        {
            "pt_id": "N-PT-0012",
            "prefix": "01",
            "street": "Str. Florilor",
            "base_lon": 26.1021,
            "base_lat": 44.4305,
            "dx_pole": 0.0003,
            "dy_pole": 0.0002,
            "dx_box": 0.0004,
            "dy_box": 0.0003,
            "n_clients": 14,
            "prosumer_indices": {1, 5, 9},  # index 1 is C-000123 / SP-0123
        },
        {
            "pt_id": "N-PT-0013",
            "prefix": "02",
            "street": "Str. Teilor",
            "base_lon": 26.1040,
            "base_lat": 44.4311,
            "dx_pole": 0.00025,
            "dy_pole": 0.00035,
            "dx_box": 0.00035,
            "dy_box": 0.00045,
            "n_clients": 13,
            "prosumer_indices": {3, 7, 11},
        },
        {
            "pt_id": "N-PT-0014",
            "prefix": "03",
            "street": "Str. Morii",
            "base_lon": 26.1070,
            "base_lat": 44.4335,
            "dx_pole": 0.00035,
            "dy_pole": 0.00025,
            "dx_box": 0.0005,
            "dy_box": 0.0003,
            "n_clients": 13,
            "prosumer_indices": {2, 8},
        },
    ]

    edge_counter = 1000

    for z_idx, zcfg in enumerate(zones_cfg, start=1):
        pt_id = zcfg["pt_id"]
        pref = zcfg["prefix"]
        street = zcfg["street"]
        base_lon = zcfg["base_lon"]
        base_lat = zcfg["base_lat"]
        dx_p = zcfg["dx_pole"]
        dy_p = zcfg["dy_pole"]

        # --- A. Distribution Boxes (4 per zone) ---
        cd_ids: list[str] = []
        for c in range(1, 5):
            cd_id = f"N-CD-{pref}{c:02d}" if not (z_idx == 1 and c == 1) else "N-CD-0031"
            cd_ids.append(cd_id)
            c_lon = _round_coord(base_lon + (c * 0.0003) + 0.0002)
            c_lat = _round_coord(base_lat + (c * 0.0002) + 0.0003)
            nodes.append(
                {
                    "id": cd_id,
                    "kind": "distribution_box",
                    "voltage": "LV",
                    "code": f"CD-{pref}{c:02d}",
                    "name": f"CD {pref}{c:02d} {street}",
                    "attrs": {"subtype": "FD-4", "material": "polyester"},
                    "gis_last_update": "2019-03-11",
                    "source": "gis",
                    "geom": {"type": "Point", "coordinates": [c_lon, c_lat]},
                }
            )

        # --- B. Branch Boxes (2 per zone) ---
        cr_ids: list[str] = []
        for r in range(1, 3):
            cr_id = f"N-CR-{pref}{r:02d}"
            cr_ids.append(cr_id)
            r_lon = _round_coord(base_lon + (r * 0.0004) + 0.0001)
            r_lat = _round_coord(base_lat + (r * 0.0003) - 0.0001)
            nodes.append(
                {
                    "id": cr_id,
                    "kind": "branch_box",
                    "voltage": "LV",
                    "code": f"CR-{pref}{r:02d}",
                    "name": f"Cutie ramificatie {pref}{r:02d}",
                    "attrs": {"subtype": "CR-3", "material": "metal"},
                    "gis_last_update": "2019-03-11",
                    "source": "gis",
                    "geom": {"type": "Point", "coordinates": [r_lon, r_lat]},
                }
            )

        # --- C. 20 Poles per zone (total 60 poles across 3 zones) ---
        pole_ids: list[str] = []
        for p in range(1, 21):
            pole_id = f"N-P-{pref}{p:02d}" if not (z_idx == 1 and p == 1) else "N-P-0101"
            pole_ids.append(pole_id)
            # Circuit A (poles 1..10), Circuit B (poles 11..20)
            if p <= 10:
                p_lon = _round_coord(base_lon + (p * dx_p * 0.6))
                p_lat = _round_coord(base_lat + (p * dy_p * 0.6))
            else:
                p_lon = _round_coord(base_lon - ((p - 10) * dx_p * 0.5))
                p_lat = _round_coord(base_lat + ((p - 10) * dy_p * 0.7))

            nodes.append(
                {
                    "id": pole_id,
                    "kind": "pole",
                    "voltage": "LV",
                    "code": f"P-{pref}{p:02d}",
                    "name": f"Stalp {pref}{p:02d} Beton",
                    "attrs": {"material": "concrete", "subtype": "SE-4"},
                    "gis_last_update": "2018-09-01",
                    "source": "gis",
                    "geom": {"type": "Point", "coordinates": [p_lon, p_lat]},
                }
            )

        # --- D. Connect Underground Circuit (LES) to PT ---
        # For Zone 1, edge to CD-0031 is E-0451
        if z_idx == 1:
            edges.append(
                {
                    "id": "E-0451",
                    "kind": "underground_cable",
                    "voltage": "LV",
                    "from_node": pt_id,
                    "to_node": "N-CD-0031",
                    "geom": {
                        "type": "LineString",
                        "coordinates": [
                            [base_lon, base_lat],
                            [base_lon + 0.0004, base_lat + 0.0003],
                            nodes[nodes_index(nodes, "N-CD-0031")]["geom"]["coordinates"],
                        ],
                    },
                    "attrs": {
                        "section_mm2": 150,
                        "material": "Al",
                        "conductor_type": "NA2XBY",
                        "install_year": 2008,
                    },
                    "spec_code": "TS-88812",
                    "gis_last_update": "2019-03-11",
                }
            )
        else:
            edge_counter += 1
            e_les_id = f"E-{edge_counter}"
            edges.append(
                {
                    "id": e_les_id,
                    "kind": "underground_cable",
                    "voltage": "LV",
                    "from_node": pt_id,
                    "to_node": cd_ids[0],
                    "geom": {
                        "type": "LineString",
                        "coordinates": [
                            [base_lon, base_lat],
                            nodes[nodes_index(nodes, cd_ids[0])]["geom"]["coordinates"],
                        ],
                    },
                    "attrs": {
                        "section_mm2": 150,
                        "material": "Al",
                        "conductor_type": "NA2XBY",
                        "install_year": 2012,
                    },
                    "spec_code": "TS-88812",
                    "gis_last_update": "2019-03-11",
                }
            )

        # Connect CD chain: CD1 -> CR1 -> CD2, CD2 -> CD3, CD3 -> CR2 -> CD4
        cd_pairs = [
            (cd_ids[0], cr_ids[0]),
            (cr_ids[0], cd_ids[1]),
            (cd_ids[1], cd_ids[2]),
            (cd_ids[2], cr_ids[1]),
            (cr_ids[1], cd_ids[3]),
        ]
        for src, dst in cd_pairs:
            edge_counter += 1
            e_id = f"E-{edge_counter}"
            coord_src = nodes[nodes_index(nodes, src)]["geom"]["coordinates"]
            coord_dst = nodes[nodes_index(nodes, dst)]["geom"]["coordinates"]
            edges.append(
                {
                    "id": e_id,
                    "kind": "underground_cable",
                    "voltage": "LV",
                    "from_node": src,
                    "to_node": dst,
                    "geom": {"type": "LineString", "coordinates": [coord_src, coord_dst]},
                    "attrs": {"section_mm2": 150, "material": "Al", "conductor_type": "NA2XBY"},
                    "spec_code": "TS-88812",
                    "gis_last_update": "2019-03-11",
                }
            )

        # --- E. Connect Overhead Circuit (LEA) to PT ---
        # Circuit A: PT -> P1 -> P2 -> ... -> P10
        edge_counter += 1
        edges.append(
            {
                "id": f"E-{edge_counter}",
                "kind": "overhead_line",
                "voltage": "LV",
                "from_node": pt_id,
                "to_node": pole_ids[0],
                "geom": {
                    "type": "LineString",
                    "coordinates": [
                        [base_lon, base_lat],
                        nodes[nodes_index(nodes, pole_ids[0])]["geom"]["coordinates"],
                    ],
                },
                "attrs": {"section_mm2": 50, "material": "Al", "conductor_type": "Ol-Al"},
                "spec_code": "TS-50001",
                "gis_last_update": "2018-09-01",
            }
        )

        for p_idx in range(9):
            edge_counter += 1
            src_p = pole_ids[p_idx]
            dst_p = pole_ids[p_idx + 1]
            coord_src = nodes[nodes_index(nodes, src_p)]["geom"]["coordinates"]
            coord_dst = nodes[nodes_index(nodes, dst_p)]["geom"]["coordinates"]
            edges.append(
                {
                    "id": f"E-{edge_counter}",
                    "kind": "overhead_line",
                    "voltage": "LV",
                    "from_node": src_p,
                    "to_node": dst_p,
                    "geom": {"type": "LineString", "coordinates": [coord_src, coord_dst]},
                    "attrs": {"section_mm2": 50, "material": "Al", "conductor_type": "Ol-Al"},
                    "spec_code": "TS-50001",
                    "gis_last_update": "2018-09-01",
                }
            )

        # Circuit B: PT -> P11 -> P12 -> ... -> P20
        edge_counter += 1
        edges.append(
            {
                "id": f"E-{edge_counter}",
                "kind": "overhead_line",
                "voltage": "LV",
                "from_node": pt_id,
                "to_node": pole_ids[10],
                "geom": {
                    "type": "LineString",
                    "coordinates": [
                        [base_lon, base_lat],
                        nodes[nodes_index(nodes, pole_ids[10])]["geom"]["coordinates"],
                    ],
                },
                "attrs": {"section_mm2": 70, "material": "Al", "conductor_type": "Ol-Al"},
                "spec_code": "TS-50002",
                "gis_last_update": "2018-09-01",
            }
        )

        for p_idx in range(10, 19):
            edge_counter += 1
            src_p = pole_ids[p_idx]
            dst_p = pole_ids[p_idx + 1]
            coord_src = nodes[nodes_index(nodes, src_p)]["geom"]["coordinates"]
            coord_dst = nodes[nodes_index(nodes, dst_p)]["geom"]["coordinates"]
            edges.append(
                {
                    "id": f"E-{edge_counter}",
                    "kind": "overhead_line",
                    "voltage": "LV",
                    "from_node": src_p,
                    "to_node": dst_p,
                    "geom": {"type": "LineString", "coordinates": [coord_src, coord_dst]},
                    "attrs": {"section_mm2": 70, "material": "Al", "conductor_type": "Ol-Al"},
                    "spec_code": "TS-50002",
                    "gis_last_update": "2018-09-01",
                }
            )

        # Connect a few CD boxes to adjacent poles for mixed topology
        edge_counter += 1
        p_anchor = pole_ids[3]
        cd_anchor = cd_ids[1]
        edges.append(
            {
                "id": f"E-{edge_counter}",
                "kind": "underground_cable",
                "voltage": "LV",
                "from_node": p_anchor,
                "to_node": cd_anchor,
                "geom": {
                    "type": "LineString",
                    "coordinates": [
                        nodes[nodes_index(nodes, p_anchor)]["geom"]["coordinates"],
                        nodes[nodes_index(nodes, cd_anchor)]["geom"]["coordinates"],
                    ],
                },
                "attrs": {"section_mm2": 95, "material": "Al", "conductor_type": "NA2XBY"},
                "spec_code": "TS-88812",
                "gis_last_update": "2019-03-11",
            }
        )

        # --- F. Service Points and Clients ---
        # Attach service points to poles and CD boxes
        attach_nodes = [cd_ids[0], cd_ids[1], cd_ids[2], cd_ids[3]] + [
            pole_ids[i] for i in (1, 3, 5, 7, 9, 11, 13, 15, 17, 19)
        ]

        n_clients_zone = zcfg["n_clients"]
        prosumer_indices = zcfg["prosumer_indices"]

        for ci in range(1, n_clients_zone + 1):
            if z_idx == 1 and ci == 1:
                sp_id = "N-SP-0123"
                sp_code = "SP-123"
                sp_name = "Bransament Str. Florilor 12"
                client_code = "C-000123"
                pod = "POD-RO-000123"
                address = "Str. Florilor 12"
                parent_node_id = "N-CD-0031"
                service_edge_id = "E-0901"
            else:
                sp_id = f"N-SP-{pref}{ci:02d}"
                sp_code = f"SP-{pref}{ci:02d}"
                sp_name = f"Bransament {street} {ci * 2}"
                client_code = f"C-{pref}{ci:04d}"
                pod = f"POD-RO-{pref}{ci:04d}"
                address = f"{street} nr. {ci * 2}"
                parent_node_id = attach_nodes[(ci - 1) % len(attach_nodes)]
                edge_counter += 1
                service_edge_id = f"E-{edge_counter}"

            parent_coord = nodes[nodes_index(nodes, parent_node_id)]["geom"]["coordinates"]
            sp_lon = _round_coord(parent_coord[0] + 0.00015)
            sp_lat = _round_coord(parent_coord[1] + 0.0001)

            # Add Service Point node
            nodes.append(
                {
                    "id": sp_id,
                    "kind": "service_point",
                    "voltage": "LV",
                    "code": sp_code,
                    "name": sp_name,
                    "attrs": {"monophase": ci % 2 != 0},
                    "gis_last_update": "2022-04-10",
                    "source": "gis",
                    "geom": {"type": "Point", "coordinates": [sp_lon, sp_lat]},
                }
            )

            # Add Service Drop Edge
            edges.append(
                {
                    "id": service_edge_id,
                    "kind": "service_drop",
                    "voltage": "LV",
                    "from_node": parent_node_id,
                    "to_node": sp_id,
                    "geom": {
                        "type": "LineString",
                        "coordinates": [parent_coord, [sp_lon, sp_lat]],
                    },
                    "attrs": {"section_mm2": 16, "material": "Al", "conductor_type": "TYIR"},
                    "spec_code": "TS-44101",
                    "gis_last_update": "2022-04-10",
                }
            )

            # Client record
            is_prosumer = ci in prosumer_indices
            client_type = "prosumer" if is_prosumer else "consumer"
            pv_kw = 5.0 if is_prosumer else None
            contracted_kw = 7.0 if is_prosumer else 5.0

            clients.append(
                {
                    "code": client_code,
                    "pod": pod,
                    "node_id": sp_id,
                    "type": client_type,
                    "contracted_kw": contracted_kw,
                    "pv_kw": pv_kw,
                    "address": address,
                    "geom": {"type": "Point", "coordinates": [sp_lon, sp_lat]},
                }
            )

    return {
        "nodes": nodes,
        "edges": edges,
        "clients": clients,
        "techspecs": techspecs,
    }


def nodes_index(nodes: list[dict[str, Any]], node_id: str) -> int:
    for idx, n in enumerate(nodes):
        if n["id"] == node_id:
            return idx
    raise KeyError(f"Node id {node_id} not found in node list")


def build_docs() -> dict[str, str]:
    return {
        "WO-2291.txt": (
            "SOCIETATEA DE DISTRIBUTIE ENERGIE ELECTRICA\n"
            "ORDIN DE LUCRU NR. WO-2291\n"
            "Data emiterii: 2026-10-20\n"
            "Data finalizarii: 2026-10-25\n"
            "Echipa interventie: Formatia LES Sud / Ing. Popescu Ion\n"
            "Zona: PT 1234 Str. Florilor (Cod: 41-1234)\n"
            "Target Asset: E-0451\n"
            "Descriere lucrare: Deviatie cablu LES JT 0.4kV afectat de lucrarile edilitare.\n"
            "Tronson: de la PT 1234 la Firida CD 31 Florilor (N-CD-0031).\n"
            "Constatare in teren: cablu LES mutat pe partea dreapta a sensului giratoriu, "
            "traseu modificat cu 14.2 metri fata de amplasamentul initial din proiect.\n"
            "Material utilizat: NA2XBY 4x150 mm2 Al, lungime 96.4 metri.\n"
            "Lucrare receptionata si pusa sub tensiune conform normativelor fara obiectiuni.\n"
        ),
        "WO-2292.txt": (
            "SOCIETATEA DE DISTRIBUTIE ENERGIE ELECTRICA\n"
            "ORDIN DE LUCRU NR. WO-2292\n"
            "Data emiterii: 2026-09-12\n"
            "Data finalizarii: 2026-09-15\n"
            "Echipa interventie: Formatia LEA MT/JT / Tehnician Radu Mihai\n"
            "Zona: PT 1235 Str. Teilor (Cod: 41-1235)\n"
            "Target Asset: N-P-0205\n"
            "Descriere lucrare: Inlocuire stalp beton degradat pe plecarea LEA Str. Teilor.\n"
            "Amplasament: Stalp N-P-0205 inlocuit cu stalp nou beton armat tip SE-4.\n"
            "Modificare conexiuni: Racord consumator Str. Teilor nr. 10 rebransat conform normativelor.\n"
            "Lucrare finalizata, tensiune restabilita la data de 2026-09-15.\n"
        ),
        "ATR-1044.txt": (
            "AVIZ TEHNIC DE RACORDARE (ATR)\n"
            "Nr. ATR-1044 din 15.01.2026\n"
            "Proiect: PRJ-1044\n"
            "Beneficiar: C-000123 (Str. Florilor 12)\n"
            "Solutie tehnica de racordare:\n"
            "Racordare prosumator casnic la reteaua de joasa tensiune a PT 1234 Str. Florilor (N-PT-0012).\n"
            "Punct de racordare: Firida N-CD-0031.\n"
            "Putere aprobata pentru consum: 7.0 kW.\n"
            "Putere aprobata pentru evacuare (generator fotovoltaic): 5.0 kW.\n"
            "Bransament trifazat subteran cablu LES 4x25 Cu, lungime proiectata 32 m (E-0901).\n"
            "Grup de masura amplasat la limita de proprietate (Punct de delimitare N-SP-0123).\n"
            "Valabilitate aviz: 12 luni.\n"
        ),
        "PIF-1044.txt": (
            "PROCES-VERBAL DE PUNERE IN FUNCTIUNE (PIF)\n"
            "Nr. PIF-1044 din 10.04.2026\n"
            "Proiect referinta: PRJ-1044\n"
            "Conform ATR nr. ATR-1044 din 15.01.2026\n"
            "Comisia de receptie intrunita la data de 10.04.2026 la adresa Str. Florilor 12:\n"
            "- Reprezentant operator distributie: Ing. Ionescu Dan\n"
            "- Executant lucrare: SC ElectroInstal SRL\n"
            "- Beneficiar: C-000123\n"
            "Constatari:\n"
            "Instalatia de racordare a fost executata conform proiectului tehnic avizat.\n"
            "S-a montat contor inteligent bidirectional la limita de proprietate in firida.\n"
            "Capacitate panouri fotovoltaice instalate: 5.0 kW invertor trifazat.\n"
            "Punct de delimitare si masura: Punct de Delimitare N-SP-0123.\n"
            "Instalatia indeplineste cerintele tehnice si s-a pus sub tensiune la data de 10.04.2026.\n"
        ),
    }


def write_mini_town(target_dir: Path | str) -> Path:
    out = Path(target_dir)
    out.mkdir(parents=True, exist_ok=True)
    docs_dir = out / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    data = build_mini_town()

    # nodes.geojson
    nodes_fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": n["geom"],
                "properties": {k: v for k, v in n.items() if k != "geom"},
            }
            for n in data["nodes"]
        ],
    }
    (out / "nodes.geojson").write_text(json.dumps(nodes_fc, indent=2), encoding="utf-8")

    # edges.geojson
    edges_fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": e["geom"],
                "properties": {k: v for k, v in e.items() if k != "geom"},
            }
            for e in data["edges"]
        ],
    }
    (out / "edges.geojson").write_text(json.dumps(edges_fc, indent=2), encoding="utf-8")

    # clients.geojson
    clients_fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": c["geom"],
                "properties": {k: v for k, v in c.items() if k != "geom"},
            }
            for c in data["clients"]
        ],
    }
    (out / "clients.geojson").write_text(json.dumps(clients_fc, indent=2), encoding="utf-8")

    # techspec.csv
    with (out / "techspec.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["spec_code", "material", "length_m", "section_mm2", "updated_at"]
        )
        writer.writeheader()
        for ts in data["techspecs"]:
            writer.writerow(ts)

    # docs/*.txt
    docs = build_docs()
    for fname, content in docs.items():
        (docs_dir / fname).write_text(content, encoding="utf-8")

    # README.md
    readme_content = f"""# Mini Town Fixture (data/fixtures/mini)

Synthetic standard fixture for GridTrust integration tests and fallback demo.

## Topology Summary
- **Substation**: 1 HV/MV substation (`N-SS-0001` Statie 110/20kV Obor)
- **MV Feeder**: Connects Substation to 3 Transformer Posts (`N-PT-0012`, `N-PT-0013`, `N-PT-0014`)
- **PTs (Zones)**:
  - `Z-N-PT-0012`: PT 1234 Str. Florilor (400 kVA)
  - `Z-N-PT-0013`: PT 1235 Str. Teilor (630 kVA)
  - `Z-N-PT-0014`: PT 1236 Str. Morii (250 kVA)
- **Nodes count**: {len(data["nodes"])}
  - Poles: {sum(1 for n in data["nodes"] if n["kind"] == "pole")} (20 per zone)
  - Distribution Boxes: {sum(1 for n in data["nodes"] if n["kind"] == "distribution_box")}
  - Branch Boxes: {sum(1 for n in data["nodes"] if n["kind"] == "branch_box")}
  - Service Points: {sum(1 for n in data["nodes"] if n["kind"] == "service_point")}
- **Edges count**: {len(data["edges"])}
  - LEA (overhead_line): {sum(1 for e in data["edges"] if e["kind"] == "overhead_line")}
  - LES (underground_cable): {sum(1 for e in data["edges"] if e["kind"] == "underground_cable")}
  - Service Drops: {sum(1 for e in data["edges"] if e["kind"] == "service_drop")}
- **Clients**: {len(data["clients"])} (32 consumers, 8 prosumers with PV)
- **TechSpecs**: {len(data["techspecs"])} edge specifications

## Associated Documents (docs/)
- `WO-2291.txt`: Closed work order describing rerouted LES cable `E-0451` on Str. Florilor.
- `WO-2292.txt`: Closed work order describing pole replacement `N-P-0205` on Str. Teilor.
- `ATR-1044.txt`: Aviz Tehnic de Racordare for prosumer `C-000123` (Lineage: PRJ-1044).
- `PIF-1044.txt`: Proces-Verbal de Punere in Functiune confirming installation (Lineage: PRJ-1044).
"""
    (out / "README.md").write_text(readme_content, encoding="utf-8")

    return out


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[3]
    target = repo_root / "data" / "fixtures" / "mini"
    print(f"Writing mini town fixture to {target}...")
    write_mini_town(target)
    print("Done!")
