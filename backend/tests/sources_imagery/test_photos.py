"""Tests for own photos handler and bulk EXIF importer (T-71, R-p1-010)."""

import json
import struct

from gridtrust.sources.imagery.models import ImageRecord
from gridtrust.sources.imagery.photos import (
    extract_exif,
    extract_jpeg_dimensions,
    handle_photo_upload,
    import_photo_folder,
)


def _make_dummy_jpeg(
    width: int = 1600,
    height: int = 1200,
    include_exif: bool = True,
    lat_deg: float = 44.2805,
    lon_deg: float = 26.0645,
    compass: float = 135.5,
) -> bytes:
    """Build a minimal binary JPEG stream with SOF0 and optional APP1 EXIF."""
    # SOI
    data = bytearray(b"\xff\xd8")

    if include_exif:
        # Build TIFF structure: Little-Endian "II"
        # 8 bytes header: 'II', 0x002a, ifd0 offset (8)
        tiff = bytearray(b"II*\x00\x08\x00\x00\x00")

        # IFD0: 3 tags:
        # Tag 0x0132 (DateTime, ASCII), Tag 0x8825 (GPS IFD, LONG), Tag 0x8769 (Exif IFD, LONG)
        num_tags = 3
        tiff.extend(struct.pack("<H", num_tags))

        # Tag 1: DateTime (0x0132) -> offset to date string
        # Tag 2: GPSInfo (0x8825) -> offset to GPS IFD
        # Tag 3: ExifOffset (0x8769) -> offset to Exif IFD
        # Calculate offsets
        ifd0_end = 8 + 2 + num_tags * 12 + 4  # +4 for next IFD offset (0)

        date_str = b"2026:07:15 14:30:00\x00"
        date_offset = ifd0_end

        gps_offset = date_offset + len(date_str)
        # Pad to even
        if gps_offset % 2 != 0:
            gps_offset += 1

        # We'll calculate Exif IFD offset after GPS IFD
        # GPS IFD: 5 tags:
        # 1: GPSLatitudeRef ('N'), 2: GPSLatitude (3 rationals = 24 bytes),
        # 3: GPSLongitudeRef ('E'), 4: GPSLongitude (3 rationals = 24 bytes),
        # 17: GPSImgDirection (1 rational = 8 bytes)
        gps_tags_count = 5
        gps_ifd_size = 2 + gps_tags_count * 12 + 4
        gps_data_offset = gps_offset + gps_ifd_size

        exif_offset = gps_data_offset + 24 + 24 + 8
        exif_tags_count = 1
        exif_ifd_size = 2 + exif_tags_count * 12 + 4
        exif_data_offset = exif_offset + exif_ifd_size

        # Write IFD0 entries
        tiff.extend(struct.pack("<HHII", 0x0132, 2, len(date_str), date_offset))
        tiff.extend(struct.pack("<HHII", 0x8825, 4, 1, gps_offset))
        tiff.extend(struct.pack("<HHII", 0x8769, 4, 1, exif_offset))
        tiff.extend(b"\x00\x00\x00\x00")  # Next IFD = 0

        # Data for date
        tiff.extend(date_str)
        if len(tiff) < gps_offset:
            tiff.extend(b"\x00" * (gps_offset - len(tiff)))

        # GPS IFD
        lat_rationals_offset = gps_data_offset
        lon_rationals_offset = lat_rationals_offset + 24
        compass_rational_offset = lon_rationals_offset + 24

        tiff.extend(struct.pack("<H", gps_tags_count))
        # Tag 1: GPSLatitudeRef
        tiff.extend(struct.pack("<HHI4s", 1, 2, 2, b"N\x00\x00\x00"))
        # Tag 2: GPSLatitude
        tiff.extend(struct.pack("<HHII", 2, 5, 3, lat_rationals_offset))
        # Tag 3: GPSLongitudeRef
        tiff.extend(struct.pack("<HHI4s", 3, 2, 2, b"E\x00\x00\x00"))
        # Tag 4: GPSLongitude
        tiff.extend(struct.pack("<HHII", 4, 5, 3, lon_rationals_offset))
        # Tag 17: GPSImgDirection
        tiff.extend(struct.pack("<HHII", 17, 5, 1, compass_rational_offset))
        tiff.extend(b"\x00\x00\x00\x00")  # Next IFD

        # Lat rationals: deg, min, sec (44 deg, 16 min, 49.8 sec)
        lat_d = int(lat_deg)
        lat_m = int((lat_deg - lat_d) * 60)
        lat_s = int(round(((lat_deg - lat_d) * 60 - lat_m) * 60 * 100))
        tiff.extend(struct.pack("<IIIIII", lat_d, 1, lat_m, 1, lat_s, 100))

        # Lon rationals: 26 deg, 3 min, 52.2 sec
        lon_d = int(lon_deg)
        lon_m = int((lon_deg - lon_d) * 60)
        lon_s = int(round(((lon_deg - lon_d) * 60 - lon_m) * 60 * 100))
        tiff.extend(struct.pack("<IIIIII", lon_d, 1, lon_m, 1, lon_s, 100))

        # Compass rational
        compass_num = int(round(compass * 10))
        tiff.extend(struct.pack("<II", compass_num, 10))

        # Exif IFD
        if len(tiff) < exif_offset:
            tiff.extend(b"\x00" * (exif_offset - len(tiff)))

        tiff.extend(struct.pack("<H", exif_tags_count))
        # FocalLength 0x920A (4.25 mm)
        focal_offset = exif_data_offset
        tiff.extend(struct.pack("<HHII", 0x920A, 5, 1, focal_offset))
        tiff.extend(b"\x00\x00\x00\x00")

        # Focal value 425 / 100
        tiff.extend(struct.pack("<II", 425, 100))

        # Wrap in APP1
        app1_payload = b"Exif\x00\x00" + bytes(tiff)
        app1_len = len(app1_payload) + 2
        data.extend(b"\xff\xe1")
        data.extend(struct.pack(">H", app1_len))
        data.extend(app1_payload)

    # SOF0 (0xFFC0): precision 8, height, width, 3 components
    sof_len = 8 + 3 * 3
    data.extend(b"\xff\xc0")
    data.extend(struct.pack(">H", sof_len))
    data.extend(struct.pack(">BHHB", 8, height, width, 3))
    # Dummy components
    data.extend(b"\x01\x11\x00\x02\x11\x01\x03\x11\x01")

    # EOI
    data.extend(b"\xff\xd9")
    return bytes(data)


def test_extract_jpeg_dimensions():
    data = _make_dummy_jpeg(width=1920, height=1080)
    w, h = extract_jpeg_dimensions(data)
    assert w == 1920
    assert h == 1080

    # Fallback on corrupt data
    w2, h2 = extract_jpeg_dimensions(b"not a jpeg")
    assert w2 == 1024
    assert h2 == 768


def test_extract_exif_synthetic():
    data = _make_dummy_jpeg(
        width=1600,
        height=1200,
        lat_deg=44.2805,
        lon_deg=26.0645,
        compass=135.5,
    )
    exif = extract_exif(data)
    assert abs(exif["lat"] - 44.2805) < 0.001
    assert abs(exif["lon"] - 26.0645) < 0.001
    assert abs(exif["compass_deg"] - 135.5) < 0.2
    assert exif["captured_at"] == "2026-07-15T14:30:00Z"
    assert exif["hfov_deg"] is not None


def test_handle_photo_upload(tmp_path):
    data = _make_dummy_jpeg(
        width=1200,
        height=900,
        lat_deg=44.281,
        lon_deg=26.062,
        compass=45.0,
    )
    out_dir = tmp_path / "lake" / "bronze" / "imagery" / "own_photo"

    res = handle_photo_upload(data, filename="pole_01.jpg", out_dir=out_dir)
    assert res["detections_queued"] is True
    image_id = res["image_id"]
    assert image_id.startswith("own:")

    thumb_file = out_dir / "thumbs" / f"{image_id}.jpg"
    assert thumb_file.exists()

    images_file = out_dir / "images.jsonl"
    assert images_file.exists()

    lines = [json.loads(line) for line in images_file.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 1
    rec = ImageRecord.model_validate(lines[0])
    assert rec.id == image_id
    assert rec.source == "own_photo"
    assert abs(rec.lat - 44.281) < 0.001
    assert abs(rec.lon - 26.062) < 0.001
    assert abs(rec.compass_deg - 45.0) < 0.5
    assert rec.licence == "GridTrust team"

    # Deduplication test: uploading same bytes again must not create duplicate line
    res2 = handle_photo_upload(data, filename="pole_01.jpg", out_dir=out_dir)
    assert res2["image_id"] == image_id
    lines2 = [json.loads(line) for line in images_file.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines2) == 1


def test_import_photo_folder(tmp_path):
    src_dir = tmp_path / "camera_import"
    src_dir.mkdir()

    # Create 3 synthetic photos
    (src_dir / "img1.jpg").write_bytes(_make_dummy_jpeg(width=800, height=600, compass=10.0))
    (src_dir / "img2.jpg").write_bytes(_make_dummy_jpeg(width=800, height=600, compass=90.0))
    (src_dir / "img3.jpeg").write_bytes(_make_dummy_jpeg(width=800, height=600, compass=180.0))

    out_dir = tmp_path / "lake" / "bronze" / "imagery" / "own_photo"
    results = import_photo_folder(src_dir, out_dir=out_dir)

    assert len(results) == 3
    images_file = out_dir / "images.jsonl"
    assert images_file.exists()
    lines = [line for line in images_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 3
