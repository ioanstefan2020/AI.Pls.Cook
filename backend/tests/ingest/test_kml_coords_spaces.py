"""Review finding (p1): KML coordinates with spaces around commas parse."""

from gridtrust.ingest.kml import _coords


def test_coords_with_spaces_around_commas():
    assert _coords("26.1, 44.4 26.2 ,44.5,0") == [[26.1, 44.4], [26.2, 44.5]]
    assert _coords(" 26.1,44.4,0\n 26.2,44.5,0 ") == [[26.1, 44.4], [26.2, 44.5]]
