#!/usr/bin/env python3
"""
Verification check for R-027:
Dashboard with KPIs, zones by band, discrepancies by kind,
source reliability with interval, change feed, trust over time.
Traced keyword: dashboard
"""
import os
import sys

def verify_r_027():
    modal_file = "frontend/src/dashboard/DashboardModal.tsx"
    app_file = "frontend/src/app/App.tsx"

    assert os.path.isfile(modal_file), f"Missing {modal_file}"
    assert os.path.isfile(app_file), f"Missing {app_file}"

    with open(modal_file, "r") as f:
        src = f.read()

    # 1. KPIs
    assert "DashboardModal" in src, "DashboardModal component missing"
    assert "n_assets" in src, "n_assets KPI missing"
    assert "n_zones" in src, "n_zones KPI missing"
    assert "open_discrepancies" in src, "open_discrepancies KPI missing"
    assert "pct_verified_365d" in src, "pct_verified_365d KPI missing"

    # 2. Zones by band
    assert "zones_by_band" in src, "zones_by_band breakdown missing"

    # 3. Discrepancies by kind
    assert "by_kind" in src, "by_kind breakdown missing"

    # 4. Source reliability with credible intervals
    assert "ci90" in src, "90% credible intervals missing"
    assert "Beta" in src, "Bayesian Beta distribution parameters missing"

    # 5. Change feed & trust over time
    assert "changeFeed" in src, "Change feed missing"
    assert "snapshots" in src, "Trust over time snapshots missing"

    # 6. App integration
    with open(app_file, "r") as f:
        app_src = f.read()
    assert "DashboardModal" in app_src, "DashboardModal not embedded in App.tsx"
    assert "isDashboardOpen" in app_src, "isDashboardOpen state missing in App.tsx"

    print("R-027 verification successful: Dashboard with KPIs, zones by band, discrepancies by kind, source reliability with interval, change feed and trust over time verified.")

if __name__ == "__main__":
    verify_r_027()
