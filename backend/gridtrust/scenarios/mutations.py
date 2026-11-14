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

import yaml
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
        counts: dict[str, int] | None = None,
    ) -> list[dict[str, Any]]:
        root = Path(base_fixture_path)
        out_dir = Path(output_scenario_dir)
        truth_net_dir = out_dir / "truth_network"
        truth_net_dir.mkdir(parents=True, exist_ok=True)

        # Resolve mutation counts from argument, config/scenarios.yaml, or defaults
        active_counts = self._resolve_counts(counts)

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

        used_edge_ids: set[str] = set()
        used_node_ids: set[str] = set()
        used_client_codes: set[str] = set()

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
        # 1. MOVE: move cables / lines by 10-25 meters
        # -------------------------------------------------------------
        c_move = active_counts.get("move", 10)
        move_cands = sorted(
            [
                e["properties"]["id"]
                for e in edges
                if e["properties"]["id"] != "E-0451"
                and e["properties"].get("kind") in ("underground_cable", "overhead_line")
            ]
        )
        picked_move = (
            ["E-0451"] + self.rng.sample(move_cands, k=min(c_move - 1, len(move_cands))) if c_move > 0 else []
        )

        for eid in picked_move:
            used_edge_ids.add(eid)
            mut_counter += 1
            e_idx = find_edge_idx(eid)
            old_geom = copy.deepcopy(edges[e_idx]["geometry"])
            coords = edges[e_idx]["geometry"]["coordinates"]

            offset_m = 14.2 if eid == "E-0451" else round(self.rng.uniform(10.0, 22.0), 1)
            angle = self.rng.uniform(0, 2 * math.pi)
            dx = offset_m * math.cos(angle)
            dy = offset_m * math.sin(angle)

            if len(coords) > 2:
                new_coords = [coords[0]] + [_offset_coord_m(c[0], c[1], dx, dy) for c in coords[1:]]
            else:
                new_coords = [coords[0], _offset_coord_m(coords[1][0], coords[1][1], dx, dy)]

            edges[e_idx]["geometry"]["coordinates"] = new_coords
            ground_truth.append(
                {
                    "mutation_id": f"MUT-{mut_counter:03d}",
                    "kind": "move",
                    "asset_id": eid,
                    "expected_discrepancy_kind": "moved",
                    "before": {"geometry": old_geom},
                    "after": {"geometry": edges[e_idx]["geometry"], "offset_m": offset_m},
                }
            )

        # -------------------------------------------------------------
        # 2. INSERT POLE: new poles missing in GIS
        # -------------------------------------------------------------
        c_insert = active_counts.get("insert_pole", 6)
        existing_poles = sorted(
            [n for n in nodes if n["properties"].get("kind") == "pole"],
            key=lambda n: n["properties"]["id"],
        )

        for i in range(c_insert):
            mut_counter += 1
            anchor = existing_poles[(i * 8) % len(existing_poles)]
            anc_coords = anchor["geometry"]["coordinates"]

            if i == 0:
                inserted_pole_id = "N-P-0105A"
                code = "P-0105A"
                ins_coords = _offset_coord_m(anc_coords[0], anc_coords[1], 15.0, 10.0)
            else:
                inserted_pole_id = f"N-P-10{50 + i}A"
                code = f"P-10{50 + i}A"
                ins_coords = _offset_coord_m(anc_coords[0], anc_coords[1], 20.0 + i * 2.0, 15.0 + i * 2.0)

            new_pole = {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": ins_coords},
                "properties": {
                    "id": inserted_pole_id,
                    "kind": "pole",
                    "voltage": "LV",
                    "code": code,
                    "name": f"Stalp {code} Beton Armat",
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
        # 3. NEW PROSUMER BRANCH: new service point and client missing in GIS
        # -------------------------------------------------------------
        c_prosumer = active_counts.get("new_prosumer_branch", 5)
        for i in range(c_prosumer):
            mut_counter += 1
            anchor = existing_poles[(25 + i * 5) % len(existing_poles)]
            anc_coords = anchor["geometry"]["coordinates"]

            if i == 0:
                new_sp_id = "N-SP-0999"
                cl_code = "C-000999"
                sp_coords = _offset_coord_m(anc_coords[0], anc_coords[1], 25.0, 20.0)
            else:
                new_sp_id = f"N-SP-09{90 + i}"
                cl_code = f"C-0009{90 + i}"
                sp_coords = _offset_coord_m(anc_coords[0], anc_coords[1], 30.0 + i * 2.0, 22.0 + i * 2.0)

            new_sp = {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": sp_coords},
                "properties": {
                    "id": new_sp_id,
                    "kind": "service_point",
                    "voltage": "LV",
                    "code": f"SP-{990 + i}",
                    "name": f"Bransament Nou Prosumator Str. Florilor {990 + i}",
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
                    "code": cl_code,
                    "pod": f"POD-RO-{cl_code}",
                    "node_id": new_sp_id,
                    "type": "prosumer",
                    "contracted_kw": 10.0,
                    "pv_kw": 8.0,
                    "address": f"Str. Florilor nr. {990 + i}",
                },
            }
            clients.append(new_client)

            ground_truth.append(
                {
                    "mutation_id": f"MUT-{mut_counter:03d}",
                    "kind": "new_prosumer_branch",
                    "asset_id": new_sp_id,
                    "client_code": cl_code,
                    "expected_discrepancy_kind": "missing_in_gis",
                    "before": None,
                    "after": {**new_client["properties"], "geometry": new_client["geometry"]},
                }
            )

        # -------------------------------------------------------------
        # 4. REMOVED ASSET: removed in reality (ghost in GIS)
        # -------------------------------------------------------------
        c_removed = active_counts.get("removed_asset", 10)
        rem_cands = sorted(
            [
                n["properties"]["id"]
                for n in nodes
                if n["properties"].get("kind") in ("distribution_box", "branch_box")
                and n["properties"]["id"] != "N-CD-0104"
                and n["properties"]["id"] not in used_node_ids
            ]
        )
        picked_rem = (
            ["N-CD-0104"] + self.rng.sample(rem_cands, k=min(c_removed - 1, len(rem_cands)))
            if c_removed > 0
            else []
        )

        for nid in picked_rem:
            used_node_ids.add(nid)
            mut_counter += 1
            rem_idx = find_node_idx(nid)
            before_node = copy.deepcopy(nodes[rem_idx]["properties"])
            nodes.pop(rem_idx)
            ground_truth.append(
                {
                    "mutation_id": f"MUT-{mut_counter:03d}",
                    "kind": "removed_asset",
                    "asset_id": nid,
                    "expected_discrepancy_kind": "ghost_in_gis",
                    "before": before_node,
                    "after": None,
                }
            )

        # -------------------------------------------------------------
        # 5. CLIENT MOVED PT: reconnected to a different transformer post
        # -------------------------------------------------------------
        c_moved_pt = active_counts.get("client_moved_pt", 10)
        client_cands = sorted(
            [c["properties"]["code"] for c in clients if c["properties"]["code"] != "C-010005"]
        )
        picked_clients = (
            ["C-010005"] + self.rng.sample(client_cands, k=min(c_moved_pt - 1, len(client_cands)))
            if c_moved_pt > 0
            else []
        )

        for cl_code in picked_clients:
            used_client_codes.add(cl_code)
            mut_counter += 1
            cl_idx = next(i for i, c in enumerate(clients) if c["properties"]["code"] == cl_code)
            before_client = copy.deepcopy(clients[cl_idx]["properties"])
            current_node = before_client.get("node_id", "")

            if "01" in current_node:
                target_pt = "N-PT-0013"
                target_sp = "N-SP-0205"
                orig_pt = "N-PT-0012"
            elif "02" in current_node:
                target_pt = "N-PT-0014"
                target_sp = "N-SP-0305"
                orig_pt = "N-PT-0013"
            else:
                target_pt = "N-PT-0012"
                target_sp = "N-SP-0105"
                orig_pt = "N-PT-0014"

            clients[cl_idx]["properties"]["node_id"] = target_sp
            ground_truth.append(
                {
                    "mutation_id": f"MUT-{mut_counter:03d}",
                    "kind": "client_moved_pt",
                    "asset_id": cl_code,
                    "expected_discrepancy_kind": "connectivity_mismatch",
                    "before": {"node_id": current_node, "pt_id": orig_pt},
                    "after": {"node_id": target_sp, "pt_id": target_pt},
                }
            )

        # -------------------------------------------------------------
        # 6. LEA TO LES: overhead line upgraded to underground cable
        # -------------------------------------------------------------
        c_lea = active_counts.get("lea_to_les", 5)
        lea_cands = sorted(
            [
                e["properties"]["id"]
                for e in edges
                if e["properties"]["id"] not in used_edge_ids
                and e["properties"].get("kind") == "overhead_line"
                and e["properties"]["id"] != "E-1002"
            ]
        )
        picked_lea = (
            ["E-1002"] + self.rng.sample(lea_cands, k=min(c_lea - 1, len(lea_cands))) if c_lea > 0 else []
        )

        for eid in picked_lea:
            used_edge_ids.add(eid)
            mut_counter += 1
            e_idx = find_edge_idx(eid)
            before_edge = copy.deepcopy(edges[e_idx]["properties"])
            edges[e_idx]["properties"]["kind"] = "underground_cable"
            edges[e_idx]["properties"]["attrs"] = {
                "conductor_type": "NA2XBY 4x150",
                "section_mm2": 150,
                "material": "Al",
            }
            ground_truth.append(
                {
                    "mutation_id": f"MUT-{mut_counter:03d}",
                    "kind": "lea_to_les",
                    "asset_id": eid,
                    "expected_discrepancy_kind": "attribute_mismatch",
                    "before": {"kind": before_edge["kind"], "attrs": before_edge.get("attrs")},
                    "after": {
                        "kind": "underground_cable",
                        "attrs": edges[e_idx]["properties"]["attrs"],
                    },
                }
            )

        # -------------------------------------------------------------
        # 7. ATTRIBUTE CHANGE: conductor cross-section upgraded
        # -------------------------------------------------------------
        c_attr = active_counts.get("attribute_change", 6)
        attr_cands = sorted(
            [
                e["properties"]["id"]
                for e in edges
                if e["properties"]["id"] not in used_edge_ids
                and "attrs" in e["properties"]
                and e["properties"]["id"] != "E-1003"
            ]
        )
        picked_attr = (
            ["E-1003"] + self.rng.sample(attr_cands, k=min(c_attr - 1, len(attr_cands))) if c_attr > 0 else []
        )

        for eid in picked_attr:
            used_edge_ids.add(eid)
            mut_counter += 1
            e_idx = find_edge_idx(eid)
            before_attr = copy.deepcopy(edges[e_idx]["properties"].get("attrs", {}))
            new_attrs = dict(before_attr)
            new_attrs["section_mm2"] = 95
            new_attrs["conductor_type"] = "Al-Ol 95/15"
            edges[e_idx]["properties"]["attrs"] = new_attrs
            ground_truth.append(
                {
                    "mutation_id": f"MUT-{mut_counter:03d}",
                    "kind": "attribute_change",
                    "asset_id": eid,
                    "expected_discrepancy_kind": "attribute_mismatch",
                    "before": {"attrs": before_attr},
                    "after": {"attrs": new_attrs},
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

    def _resolve_counts(self, counts: dict[str, int] | None) -> dict[str, int]:
        if counts is not None:
            return counts

        cfg_path = Path(__file__).resolve().parents[3] / "config" / "scenarios.yaml"
        if cfg_path.exists():
            try:
                cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
                loaded = cfg.get("mutations", {}).get("counts_per_seed")
                if isinstance(loaded, dict) and loaded:
                    return loaded
            except Exception:
                pass

        return {
            "move": 10,
            "insert_pole": 6,
            "new_prosumer_branch": 5,
            "removed_asset": 10,
            "client_moved_pt": 10,
            "lea_to_les": 5,
            "attribute_change": 6,
        }
