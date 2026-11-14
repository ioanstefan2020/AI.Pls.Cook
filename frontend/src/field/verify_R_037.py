#!/usr/bin/env python3
"""
Verification check for R-037:
Field PWA route shows location, tasks, trace and navigation and sends
photo reports as observations.
Traced keywords: field, pwa, photo
"""
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def verify_r_037():
    field_app_file = REPO / "frontend" / "src" / "field" / "FieldApp.tsx"
    field_api_file = REPO / "frontend" / "src" / "field" / "api.ts"
    field_types_file = REPO / "frontend" / "src" / "field" / "types.ts"
    field_test_file = REPO / "frontend" / "src" / "field" / "FieldApp.test.tsx"

    for f in [field_app_file, field_api_file, field_types_file, field_test_file]:
        assert f.is_file(), f"Missing required file: {f}"

    app_src = field_app_file.read_text(encoding="utf-8")
    api_src = field_api_file.read_text(encoding="utf-8")

    # 1. PWA & Mobile Geolocation checks
    assert "GridTrust Field" in app_src, "Missing GridTrust Field PWA title"
    assert "PWA" in app_src, "Missing PWA badge in FieldApp"
    assert "handleToggleGeolocation" in app_src, "Missing geolocation toggle in FieldApp"
    assert "navigator.geolocation" in app_src, "Missing HTML5 geolocation in FieldApp"

    # 2. Fieldwork Tasks & Navigation checks
    assert "getFieldwork" in app_src, "Missing getFieldwork in FieldApp"
    assert "https://www.google.com/maps/dir/?api=1&destination=" in app_src, "Missing Google Maps navigation URL in FieldApp"
    assert "discrepancy_id" in app_src, "Missing discrepancy_id rendering in FieldApp"

    # 3. Trace & Feeding PT checks
    assert "getFieldTrace" in app_src, "Missing getFieldTrace in FieldApp"
    assert "path_trust" in app_src, "Missing path_trust in FieldApp"
    assert "candidates" in app_src, "Missing candidates rendering in FieldApp"

    # 4. Photo Report & Observation checks
    assert "submitPhotoObservation" in app_src, "Missing submitPhotoObservation in FieldApp"
    assert 'capture="environment"' in app_src, "Missing camera environment capture in FieldApp"
    assert "/api/observations" in api_src, "Missing /api/observations in api.ts"
    assert "offline_observations" in api_src, "Missing offline_observations caching in api.ts"

    # 5. Run Vitest on FieldApp.test.tsx
    res = subprocess.run(
        ["npx", "vitest", "run", "src/field/FieldApp.test.tsx"],
        cwd=REPO / "frontend",
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        print(f"Vitest failed:\n{res.stdout}\n{res.stderr}", file=sys.stderr)
        sys.exit(res.returncode)

    print("R-037 verification successful: Field PWA route shows location, tasks, trace and navigation and sends photo reports as observations.")


if __name__ == "__main__":
    verify_r_037()
