#!/usr/bin/env python3
"""
Verification check for R-024:
Zone trust heatmap with grey hatch for no evidence.
Traced keyword: heatmap
"""
import os
import sys

def verify_r_024():
    heatmap_ts = "frontend/src/map/heatmap/ZoneHeatmap.ts"
    toggle_tsx = "frontend/src/map/heatmap/HeatmapToggle.tsx"
    map_tsx = "frontend/src/map/MapLibreMap.tsx"
    app_tsx = "frontend/src/app/App.tsx"

    for f in [heatmap_ts, toggle_tsx, map_tsx, app_tsx]:
        assert os.path.isfile(f), f"Missing required file: {f}"

    with open(heatmap_ts, "r") as f:
        src = f.read()

    # Verify heatmap layer and grey hatch fill pattern
    assert "setupZoneHeatmapLayer" in src, "setupZoneHeatmapLayer missing in ZoneHeatmap.ts"
    assert "gt-zones-hatch-layer" in src, "gt-zones-hatch-layer missing in ZoneHeatmap.ts"
    assert "gt-hatch-grey" in src, "gt-hatch-grey fill pattern missing in ZoneHeatmap.ts"
    assert "gt-zones-heatmap-fill" in src, "gt-zones-heatmap-fill choropleth missing in ZoneHeatmap.ts"
    assert "toggleZoneHeatmap" in src, "toggleZoneHeatmap function missing in ZoneHeatmap.ts"

    # Verify toggle control
    with open(toggle_tsx, "r") as f:
        toggle_src = f.read()
    assert "HeatmapToggle" in toggle_src, "HeatmapToggle component missing"

    # Verify MapLibreMap & App wiring
    with open(map_tsx, "r") as f:
        map_src = f.read()
    assert "setupZoneHeatmapLayer" in map_src, "setupZoneHeatmapLayer not wired in MapLibreMap.tsx"
    assert "toggleZoneHeatmap" in map_src, "toggleZoneHeatmap not wired in MapLibreMap.tsx"

    with open(app_tsx, "r") as f:
        app_src = f.read()
    assert "HeatmapToggle" in app_src, "HeatmapToggle not mounted in App.tsx"
    assert "heatmapEnabled" in app_src, "heatmapEnabled state missing in App.tsx"

    print("R-024 verification successful: Zone trust heatmap with grey hatch for no evidence and toggle verified.")

if __name__ == "__main__":
    verify_r_024()
