"""Scenario Factory: seeded network mutations (T-40, R-029).

Applies 7 kinds of mutations to a NetworkModel or contract fixture:
1. move (5-30 m) -> moved
2. insert_pole (e.g. P-0105 -> P-0105A) -> missing_in_gis
3. new_prosumer_branch -> missing_in_gis
4. removed_asset -> ghost_in_gis
5. client_moved_pt -> connectivity_mismatch
6. lea_to_les -> attribute_mismatch
7. attribute_change (material / section / TechSpec) -> attribute_mismatch

Emits:
- Truth network (in contract format)
- Ground truth log: data/lake/scenarios/<seed>/ground_truth.json
"""

from __future__ import annotations

import copy
import json
import math
import random
from pathlib import Path
from typing import Any

from pyproj import Transformer

_TO_3844 = Transformer.from_crs("EPSG:4326", "EPSG:3844", always_xy=True)
_TO_4326 = Transformer.from_crs("EPSG:3844", "EPSG:4326", always_xy=True)


def _offset_coord_m(lon: float, lat: float, dx_m: float, dy_m: float) -> list[float]:
    x, y = _TO_3844.transform(lon, lat)
    x_new, y_new = x + dx_m, y + dy_m
    lon_new, lat_new = _TO_4326.transform(x_new, y_new)
    return [round(lon_new, 6), round(lat_new, 6)]


class ScenarioFactory:
    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.rng = random.Random(seed)

    def apply_mutations(
        self,
        base_fixture_path: Path | str,
        output_scenario_dir: Path | str,
    ) -> list[dict[str, Any]]:
        root = Path(base_fixture_path)
        out_dir = Path(output_scenario_dir)
        truth_net_dir = out_dir / "truth_network"
        truth_net_dir.mkdir(parents=True, exist_ok=True)

        nodes_fc = json.loads((root / "nodes.geojson").read_text(encoding="utf-8"))
        edges_fc = json.loads((root / "edges.geojson").read_text(encoding="utf-8"))
        clients_fc = json.loads((root / "clients.geojson").read_text(encoding="utf-8"))
        techspec_path = root / "techspec.csv"
        techspec_content = techspec_path.read_text(encoding="utf-8") if techspec_path.exists() else ""

        nodes = nodes_fc["features"]
        edges = edges_fc["features"]
        clients = clients_fc["features"]

        ground_truth: list[dict[str, Any]] = []
        mut_counter = 0

        # Helper to find node/edge index
        def find_node_idx(nid: str) -> int:
            for i, n in enumerate(nodes):
                if n["properties"]["id"] == nid:
                    return i
            raise KeyError(nid)

        def find_edge_idx(eid: str) -> int:
            for i, e in enumerate(edges):
                if e["properties"]["id"] == eid:
                    return i
            raise KeyError(eid)

        # -------------------------------------------------------------
        # 1. MOVE: move cable E-0451 by 14.2 meters
        # -------------------------------------------------------------
        mut_counter += 1
        e_idx = find_edge_idx("E-0451")
        old_geom = copy.deepcopy(edges[e_idx]["geometry"])
        # Shift middle and end coordinates by ~14m
        angle = self.rng.uniform(0, 2 * math.pi)
        dx = 14.2 * math.cos(angle)
        dy = 14.2 * math.sin(angle)
        new_coords = [
            edges[e_idx]["geometry"]["coordinates"][0],
            _offset_coord_m(
                edges[e_idx]["geometry"]["coordinates"][1][0],
                edges[e_idx]["geometry"]["coordinates"][1][1],
                dx,
                dy,
            ),
            _offset_coord_m(
                edges[e_idx]["geometry"]["coordinates"][2][0],
                edges[e_idx]["geometry"]["coordinates"][2][1],
                dx,
                dy,
            ),
        ]
        edges[e_idx]["geometry"]["coordinates"] = new_coords
        ground_truth.append(
            {
                "mutation_id": f"MUT-{mut_counter:03d}",
                "kind": "move",
                "asset_id": "E-0451",
                "expected_discrepancy_kind": "moved",
                "before": {"geometry": old_geom},
                "after": {"geometry": edges[e_idx]["geometry"], "offset_m": 14.2},
            }
        )

        # -------------------------------------------------------------
        # 2. INSERT POLE: P-0105 -> P-0105A (missing in GIS)
        # -------------------------------------------------------------
        mut_counter += 1
        p_anchor = nodes[find_node_idx("N-P-0105")]
        anchor_coords = p_anchor["geometry"]["coordinates"]
        inserted_coords = _offset_coord_m(anchor_coords[0], anchor_coords[1], 15.0, 10.0)
        inserted_pole_id = "N-P-0105A"
        new_pole = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": inserted_coords},
            "properties": {
                "id": inserted_pole_id,
                "kind": "pole",
                "voltage": "LV",
                "code": "P-0105A",
                "name": "Stalp 0105A Beton Armat",
                "attrs": {"material": "concrete", "subtype": "SE-4"},
                "gis_last_update": None,
                "source": "ground_truth",
            },
        }
        nodes.append(new_pole)
        ground_truth.append(
            {
                "mutation_id": f"MUT-{mut_counter:03d}",
                "kind": "insert_pole",
                "asset_id": inserted_pole_id,
                "expected_discrepancy_kind": "missing_in_gis",
                "before": None,
                "after": {**new_pole["properties"], "geometry": new_pole["geometry"]},
            }
        )

        # -------------------------------------------------------------
        # 3. NEW PROSUMER BRANCH: client C-000999 (missing in GIS)
        # -------------------------------------------------------------
        mut_counter += 1
        new_sp_id = "N-SP-0999"
        sp_coords = _offset_coord_m(anchor_coords[0], anchor_coords[1], 25.0, 20.0)
        new_sp = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": sp_coords},
            "properties": {
                "id": new_sp_id,
                "kind": "service_point",
                "voltage": "LV",
                "code": "SP-999",
                "name": "Bransament Nou Prosumator Str. Florilor 99",
                "attrs": {"monophase": False},
                "gis_last_update": None,
                "source": "ground_truth",
            },
        }
        nodes.append(new_sp)

        new_client = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": sp_coords},
            "properties": {
                "code": "C-000999",
                "pod": "POD-RO-000999",
                "node_id": new_sp_id,
                "type": "prosumer",
                "contracted_kw": 10.0,
                "pv_kw": 8.0,
                "address": "Str. Florilor nr. 99",
            },
        }
        clients.append(new_client)
        ground_truth.append(
            {
                "mutation_id": f"MUT-{mut_counter:03d}",
                "kind": "new_prosumer_branch",
                "asset_id": new_sp_id,
                "client_code": "C-000999",
                "expected_discrepancy_kind": "missing_in_gis",
                "before": None,
                "after": {**new_client["properties"], "geometry": new_client["geometry"]},
            }
        )

        # -------------------------------------------------------------
        # 4. REMOVED ASSET: N-CD-0104 removed in reality (ghost in GIS)
        # -------------------------------------------------------------
        mut_counter += 1
        rem_node_id = "N-CD-0104"
        rem_idx = find_node_idx(rem_node_id)
        before_node = copy.deepcopy(nodes[rem_idx]["properties"])
        # Remove from truth network
        nodes.pop(rem_idx)
        ground_truth.append(
            {
                "mutation_id": f"MUT-{mut_counter:03d}",
                "kind": "removed_asset",
                "asset_id": rem_node_id,
                "expected_discrepancy_kind": "ghost_in_gis",
                "before": before_node,
                "after": None,
            }
        )

        # -------------------------------------------------------------
        # 5. CLIENT MOVED PT: C-010005 reconnected to PT 1235
        # -------------------------------------------------------------
        mut_counter += 1
        cl_target = "C-010005"
        cl_idx = next(i for i, c in enumerate(clients) if c["properties"]["code"] == cl_target)
        before_client = copy.deepcopy(clients[cl_idx]["properties"])
        # Change connection node to a service point in Zone 2
        clients[cl_idx]["properties"]["node_id"] = "N-SP-0205"
        ground_truth.append(
            {
                "mutation_id": f"MUT-{mut_counter:03d}",
                "kind": "client_moved_pt",
                "asset_id": cl_target,
                "expected_discrepancy_kind": "connectivity_mismatch",
                "before": {"node_id": before_client["node_id"], "pt_id": "N-PT-0012"},
                "after": {"node_id": "N-SP-0205", "pt_id": "N-PT-0013"},
            }
        )

        # -------------------------------------------------------------
        # 6. LEA TO LES: E-1002 upgraded from overhead to underground cable
        # -------------------------------------------------------------
        mut_counter += 1
        lea_edge_id = "E-1002"
        lea_idx = find_edge_idx(lea_edge_id)
        before_edge = copy.deepcopy(edges[lea_idx]["properties"])
        edges[lea_idx]["properties"]["kind"] = "underground_cable"
        edges[lea_idx]["properties"]["attrs"] = {
            "conductor_type": "NA2XBY 4x150",
            "section_mm2": 150,
            "material": "Al",
        }
        ground_truth.append(
            {
                "mutation_id": f"MUT-{mut_counter:03d}",
                "kind": "lea_to_les",
                "asset_id": lea_edge_id,
                "expected_discrepancy_kind": "attribute_mismatch",
                "before": {"kind": before_edge["kind"], "attrs": before_edge.get("attrs")},
                "after": {
                    "kind": "underground_cable",
                    "attrs": edges[lea_idx]["properties"]["attrs"],
                },
            }
        )

        # -------------------------------------------------------------
        # 7. ATTRIBUTE CHANGE: conductor cross-section upgraded
        # -------------------------------------------------------------
        mut_counter += 1
        attr_edge_id = "E-1003"
        attr_idx = find_edge_idx(attr_edge_id)
        before_attr = copy.deepcopy(edges[attr_idx]["properties"].get("attrs", {}))
        edges[attr_idx]["properties"]["attrs"]["section_mm2"] = 95
        edges[attr_idx]["properties"]["attrs"]["conductor_type"] = "Al-Ol 95/15"
        ground_truth.append(
            {
                "mutation_id": f"MUT-{mut_counter:03d}",
                "kind": "attribute_change",
                "asset_id": attr_edge_id,
                "expected_discrepancy_kind": "attribute_mismatch",
                "before": {"attrs": before_attr},
                "after": {"attrs": edges[attr_idx]["properties"]["attrs"]},
            }
        )

        # Write truth network files
        (truth_net_dir / "nodes.geojson").write_text(
            json.dumps({"type": "FeatureCollection", "features": nodes}, indent=2), encoding="utf-8"
        )
        (truth_net_dir / "edges.geojson").write_text(
            json.dumps({"type": "FeatureCollection", "features": edges}, indent=2), encoding="utf-8"
        )
        (truth_net_dir / "clients.geojson").write_text(
            json.dumps({"type": "FeatureCollection", "features": clients}, indent=2), encoding="utf-8"
        )
        if techspec_content:
            (truth_net_dir / "techspec.csv").write_text(techspec_content, encoding="utf-8")

        # Write ground truth json
        gt_path = out_dir / "ground_truth.json"
        gt_path.write_text(json.dumps(ground_truth, indent=2), encoding="utf-8")

        return ground_truth
