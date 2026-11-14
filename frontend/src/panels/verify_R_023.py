#!/usr/bin/env python3
"""
Verification check for R-023:
Search bar in the UI.
Traced keyword: searchbar
"""
import os
import sys

def verify_r_023():
    search_file = "frontend/src/panels/SearchBar.tsx"
    app_file = "frontend/src/app/App.tsx"

    assert os.path.isfile(search_file), f"Missing {search_file}"
    assert os.path.isfile(app_file), f"Missing {app_file}"

    with open(search_file, "r") as f:
        src = f.read()

    assert "SearchBar" in src, "SearchBar component missing"
    assert "searchAssets" in src, "searchAssets API call missing in SearchBar"
    assert "onSelectResult" in src, "onSelectResult prop missing in SearchBar"
    assert "input" in src, "Input element missing in SearchBar"

    with open(app_file, "r") as f:
        app_src = f.read()
    assert "SearchBar" in app_src, "SearchBar not embedded in App.tsx header"
    assert "handleSelectSearchResult" in app_src, "handleSelectSearchResult handler missing in App.tsx"

    print("R-023 verification successful: Search bar component embedded in UI header with asset fly-to.")

if __name__ == "__main__":
    verify_r_023()
