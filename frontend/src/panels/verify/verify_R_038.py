#!/usr/bin/env python3
"""
Verification check for R-038:
Verify buttons open Street View and satellite at the asset
and record an imagery check observation.
Traced keywords: verify, streetview
"""
import os
import sys

def verify_r_038():
    verify_buttons_file = "frontend/src/panels/verify/VerifyButtons.tsx"
    panel_file = "frontend/src/panels/AssetDetailPanel.tsx"

    for f in [verify_buttons_file, panel_file]:
        assert os.path.isfile(f), f"Missing required file: {f}"

    with open(verify_buttons_file, "r") as f:
        src = f.read()

    # 1. Verify Street View and Satellite deep links
    assert "streetViewUrl" in src and "map_action=pano" in src, "Street View deep link missing in VerifyButtons.tsx"
    assert "satelliteUrl" in src and "data=!3m1!1e3" in src, "Satellite deep link missing in VerifyButtons.tsx"

    # 2. Verify recording imagery check observation
    assert "handleRecordImageryCheck" in src, "handleRecordImageryCheck missing in VerifyButtons.tsx"
    assert "imagery_check" in src, "source_id imagery_check missing in VerifyButtons.tsx"
    assert "/api/observations" in src, "POST /api/observations call missing in VerifyButtons.tsx"

    # 3. Verify AssetDetailPanel wiring
    with open(panel_file, "r") as f:
        panel_src = f.read()
    assert "VerifyButtons" in panel_src, "VerifyButtons not embedded in AssetDetailPanel.tsx"
    assert "assetCoords" in panel_src, "Asset coordinates binding missing in AssetDetailPanel.tsx"

    print("R-038 verification successful: Verify buttons with Street View/satellite deep links and imagery check recording verified.")

if __name__ == "__main__":
    verify_r_038()
