"""R-002 real data and secrets protected: data/raw, data/lake, .env ignored and never tracked."""

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)


def test_r002_raw_lake_env_are_gitignored():
    for p in ("data/raw/sample.gpkg", "data/lake/gridtrust.duckdb", ".env", "x.duckdb"):
        assert _git("check-ignore", "-q", p).returncode == 0, p


def test_r002_no_raw_or_lake_files_tracked():
    assert _git("ls-files", "data/raw", "data/lake").stdout.strip() == ""


def test_r002_env_example_has_no_secrets():
    for line in (REPO / ".env.example").read_text().splitlines():
        if line.startswith(("GEMINI_API_KEY", "MAPILLARY_TOKEN")):
            assert line.split("=", 1)[1].strip() == "", line
