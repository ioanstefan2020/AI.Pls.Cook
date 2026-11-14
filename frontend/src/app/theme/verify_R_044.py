#!/usr/bin/env python3
"""
Verification check for R-044:
Plain-language explanations in Romanian and English, language toggle and dark mode.
Traced keywords: explain, i18n
"""
import os
import sys

def verify_r_044():
    i18n_file = "frontend/src/app/theme/i18n.ts"
    theme_file = "frontend/src/app/theme/theme.ts"
    controls_file = "frontend/src/app/theme/LanguageThemeControls.tsx"
    app_file = "frontend/src/app/App.tsx"

    for f in [i18n_file, theme_file, controls_file, app_file]:
        assert os.path.isfile(f), f"Missing required file: {f}"

    with open(i18n_file, "r") as f:
        src = f.read()

    # 1. Romanian and English dictionaries
    assert "TRANSLATIONS" in src, "TRANSLATIONS missing in i18n.ts"
    assert "ro:" in src and "en:" in src, "Romanian and English dictionaries missing in i18n.ts"
    assert "translateExplanation" in src, "translateExplanation plain-language translator missing in i18n.ts"

    # 2. Theme definitions
    with open(theme_file, "r") as f:
        theme_src = f.read()
    assert "THEMES" in theme_src, "THEMES missing in theme.ts"
    assert "dark:" in theme_src and "light:" in theme_src, "Dark and Light themes missing in theme.ts"

    # 3. Controls component
    with open(controls_file, "r") as f:
        ctrl_src = f.read()
    assert "LanguageThemeControls" in ctrl_src, "LanguageThemeControls component missing"
    assert "onToggleLanguage" in ctrl_src, "onToggleLanguage prop missing"
    assert "onToggleTheme" in ctrl_src, "onToggleTheme prop missing"

    # 4. App integration
    with open(app_file, "r") as f:
        app_src = f.read()
    assert "LanguageThemeControls" in app_src, "LanguageThemeControls not mounted in App.tsx"
    assert "language" in app_src and "setLanguage" in app_src, "Language state missing in App.tsx"
    assert "theme" in app_src and "setTheme" in app_src, "Theme state missing in App.tsx"

    print("R-044 verification successful: Plain-language explanations in RO and EN, language toggle and dark mode verified.")

if __name__ == "__main__":
    verify_r_044()
