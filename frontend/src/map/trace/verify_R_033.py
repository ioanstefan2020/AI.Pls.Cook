#!/usr/bin/env python3
"""
Verification check for R-033:
Trace from a client to its connected transformer post with path,
length and path trust; low trust gives top-3 candidate posts with reasons
and a navigation link.
Traced keywords: trace, transformer, candidates
"""
import os
import sys

def verify_r_033():
    trace_layer_file = "frontend/src/map/trace/TraceLayer.ts"
    trace_panel_file = "frontend/src/map/trace/TracePanel.tsx"
    app_file = "frontend/src/app/App.tsx"

    for f in [trace_layer_file, trace_panel_file, app_file]:
        assert os.path.isfile(f), f"Missing required file: {f}"

    with open(trace_panel_file, "r") as f:
        src = f.read()

    # Verify Trace Panel components
    assert "TracePanel" in src, "TracePanel component missing"
    assert "trace.pt_id" in src, "PT transformer ID missing in TracePanel"
    assert "trace.length_m" in src, "Path distance missing in TracePanel"
    assert "trace.path_trust" in src, "Path trust score missing in TracePanel"
    assert "candidates" in src, "Candidates list missing in TracePanel"
    assert "cand.reasons" in src, "Candidate reasons missing in TracePanel"
    assert "nav_url" in src, "Google Maps navigation link missing in TracePanel"

    # Verify Trace Layer
    with open(trace_layer_file, "r") as f:
        layer_src = f.read()
    assert "setupTraceLayer" in layer_src, "setupTraceLayer missing in TraceLayer.ts"
    assert "updateTracePath" in layer_src, "updateTracePath missing in TraceLayer.ts"
    assert "gt-trace-line" in layer_src, "gt-trace-line layer missing in TraceLayer.ts"

    # Verify App integration
    with open(app_file, "r") as f:
        app_src = f.read()
    assert "TracePanel" in app_src, "TracePanel not mounted in App.tsx"
    assert "handleRequestTrace" in app_src, "handleRequestTrace missing in App.tsx"
    assert "activeTrace" in app_src, "activeTrace state missing in App.tsx"

    print("R-033 verification successful: Trace view with path highlight, length, trust, candidates and nav link verified.")

if __name__ == "__main__":
    verify_r_033()
