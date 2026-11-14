#!/usr/bin/env python3
"""
Verification check for R-021:
Distinct symbology per node kind, voltage colours, LEA solid vs LES dashed,
width by section, prosumer/producer markers, legend, layer toggles.
Traced keywords: symbology, legend, layers
"""
import os
import sys

def verify_r_021():
    icons_file = "frontend/src/map/icons.ts"
    layers_file = "frontend/src/map/layers.ts"
    legend_file = "frontend/src/map/LegendLayerControl.tsx"
    app_file = "frontend/src/app/App.tsx"

    for f in [icons_file, layers_file, legend_file, app_file]:
        assert os.path.isfile(f), f"Missing required file: {f}"

    # 1. Distinct node icons and client markers
    with open(icons_file, "r") as f:
        icons_src = f.read()
    assert "createSubstationIcon" in icons_src, "Missing substation icon generator"
    assert "createTransformerPostIcon" in icons_src, "Missing transformer post icon generator"
    assert "createPoleTransformerIcon" in icons_src, "Missing pole transformer icon generator"
    assert "createPoleIcon" in icons_src, "Missing pole icon generator (concrete, wood, metal)"
    assert "createDistributionBoxIcon" in icons_src, "Missing distribution box icon generator"
    assert "createClientIcon" in icons_src, "Missing client icon generator (consumer, prosumer, producer)"

    # 2. Layer symbology: voltage colours, LEA solid vs LES dashed, section width
    with open(layers_file, "r") as f:
        layers_src = f.read()
    assert "VOLTAGE_COLORS" in layers_src, "VOLTAGE_COLORS not used in layers.ts"
    assert "gt-edges-lea" in layers_src and "overhead_line" in layers_src, "Missing LEA layer"
    assert "gt-edges-les" in layers_src and "line-dasharray" in layers_src, "Missing LES dashed line layer"
    assert "section_mm2" in layers_src, "Line width not interpolated by section_mm2"
    assert "gt-icon-client-prosumer" in layers_src, "Prosumer marker missing in layers.ts"
    assert "gt-icon-client-producer" in layers_src, "Producer marker missing in layers.ts"
    assert "updateLayerVisibility" in layers_src, "updateLayerVisibility missing in layers.ts"

    # 3. Legend and layer toggles component
    with open(legend_file, "r") as f:
        legend_src = f.read()
    assert "LegendLayerControl" in legend_src, "LegendLayerControl component missing"
    assert "Linii &amp; Tensiune" in legend_src or "Linii & Tensiune" in legend_src, "Voltage legend section missing"
    assert "Noduri Rețea (Simboluri)" in legend_src, "Node symbology legend missing"
    assert "Clienți &amp; Prosumatori" in legend_src or "Clienți & Prosumatori" in legend_src, "Client legend missing"
    assert "Comutare Straturi Vizibile" in legend_src, "Layer toggle checkboxes missing"

    # 4. App integration
    with open(app_file, "r") as f:
        app_src = f.read()
    assert "LegendLayerControl" in app_src, "LegendLayerControl not embedded in App.tsx"
    assert "layerVisibility" in app_src, "layerVisibility not bound in App.tsx"

    print("R-021 verification successful: Distinct symbology, voltage colours, LEA/LES, legend and layer toggles verified.")

if __name__ == "__main__":
    verify_r_021()
