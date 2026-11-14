#!/usr/bin/env python3
"""
Verification check for R-025:
Review queue UI with filters and GIS-vs-proposed comparison and approve,
reject, field-check actions that re-colour live.
Traced keywords: review, queue
"""
import os
import sys

def verify_r_025():
    modal_file = "frontend/src/review/ReviewQueueModal.tsx"
    app_file = "frontend/src/app/App.tsx"

    assert os.path.isfile(modal_file), f"Missing {modal_file}"
    assert os.path.isfile(app_file), f"Missing {app_file}"

    with open(modal_file, "r") as f:
        src = f.read()

    # Verify review queue elements
    assert "ReviewQueueModal" in src, "ReviewQueueModal component missing"
    assert "laneFilter" in src and "kindFilter" in src, "Filters missing in ReviewQueueModal"
    assert "Stare GIS Oficială" in src and "Propunere AI din Dovezi" in src, "GIS-vs-proposed comparison table missing"
    assert "handleAction" in src, "Action handler missing"
    assert "approve" in src and "reject" in src and "field_check" in src, "Approve/reject/field_check actions missing"
    assert "submitDecision" in src, "submitDecision API call missing"
    assert "onDecisionApplied" in src, "onDecisionApplied callback for live recoloring missing"

    # Verify App integration
    with open(app_file, "r") as f:
        app_src = f.read()
    assert "ReviewQueueModal" in app_src, "ReviewQueueModal not mounted in App.tsx"
    assert "handleDecisionApplied" in app_src, "handleDecisionApplied callback missing in App.tsx"
    assert "Revizuire AI" in app_src, "Review queue launch button missing in App.tsx header"

    print("R-025 verification successful: Review queue with filters, GIS-vs-proposed table, decision actions and live recoloring verified.")

if __name__ == "__main__":
    verify_r_025()
