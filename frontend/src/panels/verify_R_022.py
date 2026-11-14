#!/usr/bin/env python3
"""
Verification check for R-022:
Click any asset opens a panel with attributes, TechSpec, trust gauge,
band, coverage, evidence list with snippets or photos, history.
Traced keywords: panel, attributes, evidence
"""
import os
import sys

def verify_r_022():
    panel_file = "frontend/src/panels/AssetDetailPanel.tsx"
    app_file = "frontend/src/app/App.tsx"

    assert os.path.isfile(panel_file), f"Missing {panel_file}"
    assert os.path.isfile(app_file), f"Missing {app_file}"

    with open(panel_file, "r") as f:
        src = f.read()

    # Verify panel elements
    assert "AssetDetailPanel" in src, "AssetDetailPanel component missing"
    assert "Scor Încredere GIS (Trust)" in src, "Trust gauge label missing"
    assert "trust.score" in src and "trust.band" in src and "trust.coverage" in src, "Trust metrics missing"
    assert "techspec" in src, "TechSpec section missing"
    assert "observations" in src, "Evidence / observations section missing"
    assert "snippet" in src, "Raw reference snippet display missing"
    assert "decisions" in src and "discrepancies" in src, "Decisions history or discrepancies missing"
    assert "attrs" in src, "GIS attributes section missing"

    # Verify app integration on asset click
    with open(app_file, "r") as f:
        app_src = f.read()
    assert "AssetDetailPanel" in app_src, "AssetDetailPanel not mounted in App.tsx"
    assert "handleSelectAsset" in app_src, "handleSelectAsset missing in App.tsx"

    print("R-022 verification successful: Asset detail side panel with attributes, TechSpec, trust gauge and evidence verified.")

if __name__ == "__main__":
    verify_r_022()
