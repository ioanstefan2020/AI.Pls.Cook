"""QA (T-10) ingest edge cases: refusal inside the repo, determinism, bad input."""

import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from gridtrust.ingest.build import REPO, build_network

KMZ = Path(__file__).with_name("sample_like.kmz")
BACKEND = REPO / "backend"


def test_refuses_sample_output_inside_repo_outside_lake():
    out = REPO / "docs" / "qa-should-not-exist"
    with pytest.raises(ValueError, match="refusing"):
        build_network("overlay", KMZ, out_dir=out)
    assert not out.exists()


def test_refuses_dotdot_escape_from_lake():
    out = REPO / "data" / "lake" / ".." / ".." / "docs" / "qa-dotdot"
    with pytest.raises(ValueError, match="refusing"):
        build_network("overlay", KMZ, out_dir=out)
    assert not (REPO / "docs" / "qa-dotdot").exists()


def test_repeated_ingest_is_byte_identical(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for out in (a, b):
        build_network("overlay", KMZ, out_dir=out)
    for name in ("nodes.geojson", "edges.geojson", "clients.geojson", "techspec.csv"):
        assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_cli_missing_sample_in_sample_mode_fails(tmp_path):
    r = subprocess.run(
        [sys.executable, "-m", "gridtrust.ingest", "--mode", "sample", "--sample", str(tmp_path / "x.kmz")]
        + ["--out", str(tmp_path / "o")],
        cwd=BACKEND,
        capture_output=True,
        text=True,
    )
    assert r.returncode != 0


def test_qa_bug_sample_without_placemarks_is_rejected(tmp_path):
    """A KMZ with no placemarks yields an empty network and exit 0 today; the demo would then serve nothing.
    Expected: an error (no transformer post / no nodes found)."""
    kmz = tmp_path / "empty.kmz"
    with zipfile.ZipFile(kmz, "w") as z:
        z.writestr(
            "doc.kml", '<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document/></kml>'
        )
    with pytest.raises(Exception):  # noqa: B017 - any explicit failure is acceptable
        build_network("sample", kmz, out_dir=tmp_path / "out")
