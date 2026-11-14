#!/usr/bin/env python3
"""
Verification check for R-026:
Ghost diff shows the proposed geometry dashed over the GIS geometry on the map.
Traced keywords: ghost, diff
"""
import os
import sys

def verify_r_026():
    ghost_file = "frontend/src/review/GhostDiffLayer.ts"
    map_file = "frontend/src/map/MapLibreMap.tsx"
    review_file = "frontend/src/review/ReviewQueueModal.tsx"

    for f in [ghost_file, map_file, review_file]:
        assert os.path.isfile(f), f"Missing required file: {f}"

    with open(ghost_file, "r") as f:
        src = f.read()

    # Verify ghost diff layer definition: dashed pulsing line
    assert "gt-ghost-diff-line" in src, "gt-ghost-diff-line layer missing in GhostDiffLayer.ts"
    assert "gt-ghost-diff-source" in src, "gt-ghost-diff-source missing in GhostDiffLayer.ts"
    assert "line-dasharray" in src, "line-dasharray dashed property missing in GhostDiffLayer.ts"
    assert "updateGhostDiffFeature" in src, "updateGhostDiffFeature missing in GhostDiffLayer.ts"

    # Verify MapLibreMap & ReviewQueue wiring
    with open(map_file, "r") as f:
        map_src = f.read()
    assert "setupGhostDiffLayer" in map_src, "setupGhostDiffLayer not called in MapLibreMap.tsx"
    assert "updateGhostDiffFeature" in map_src, "updateGhostDiffFeature not called in MapLibreMap.tsx"
    assert "ghostDiffFeature" in map_src, "ghostDiffFeature prop missing in MapLibreMap.tsx"

    with open(review_file, "r") as f:
        rev_src = f.read()
    assert "onHighlightGhostDiff" in rev_src, "onHighlightGhostDiff prop missing in ReviewQueueModal.tsx"
    assert "Ghost Diff" in rev_src, "Ghost diff highlight notice missing in ReviewQueueModal.tsx"

    print("R-026 verification successful: Ghost diff with dashed line layer over GIS geometry verified.")

if __name__ == "__main__":
    verify_r_026()
