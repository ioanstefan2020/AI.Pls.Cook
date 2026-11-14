"""`make roads`: fill the road cache for every tile that holds an asset of the active network (and the
demo area), so routing works offline on stage (ROUTING_OFFLINE=1). Cached tiles are skipped; polite 2 s
between Overpass calls. Exit 1 when a tile is still missing (rerun later: Overpass is often at capacity)."""

from __future__ import annotations

import math
import sys
import time

from gridtrust.api.config import area
from gridtrust.network.store import get_network
from gridtrust.routing import roads


def tiles() -> list[tuple[float, float, float, float]]:
    pts: list[tuple[float, float]] = []
    for a in [*get_network().nodes(), *get_network().edges()]:
        g = a.geom or {}
        c = g.get("coordinates")
        if g.get("type") == "Point" and c:
            pts.append((c[0], c[1]))
        elif g.get("type") == "LineString" and c:
            pts += [(c[0][0], c[0][1]), (c[-1][0], c[-1][1])]
    b = area()["bbox"]
    step = roads.TILE_DEG
    for i in range(math.floor(b[0] / step), math.floor(b[2] / step) + 1):
        for j in range(math.floor(b[1] / step), math.floor(b[3] / step) + 1):
            pts.append(((i + 0.5) * step, (j + 0.5) * step))
    return sorted({roads.tile_bbox(lon, lat) for lon, lat in pts})


def main() -> int:
    missing = 0
    for n, bbox in enumerate(tiles()):
        if n:
            time.sleep(2)
        ways, warnings = roads.load_roads(bbox)
        print(f"tile {bbox}: {len(ways)} roads {'; '.join(warnings)}")
        missing += bool(warnings)
    print(f"{missing} tile(s) without roads" if missing else "all tiles cached")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
