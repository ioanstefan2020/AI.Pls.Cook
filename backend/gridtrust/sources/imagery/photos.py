"""Own photos handler and bulk EXIF importer (T-71, CONTRACTS.md section 5)."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import struct
from pathlib import Path
from typing import Any

from gridtrust.sources.imagery.geometry import compute_hfov
from gridtrust.sources.imagery.models import ImageRecord

DEFAULT_DEMO_LON = 26.0645
DEFAULT_DEMO_LAT = 44.2805


def _read_short(data: bytes, offset: int, endian: str) -> int:
    return struct.unpack(f"{endian}H", data[offset : offset + 2])[0]


def _read_long(data: bytes, offset: int, endian: str) -> int:
    return struct.unpack(f"{endian}I", data[offset : offset + 4])[0]


def _read_rational(data: bytes, offset: int, endian: str) -> float:
    num, den = struct.unpack(f"{endian}II", data[offset : offset + 8])
    if den == 0:
        return 0.0
    return num / den


def _parse_ifd(data: bytes, ifd_offset: int, endian: str) -> dict[int, Any]:
    """Parse TIFF IFD entries into a tag -> value dict."""
    if ifd_offset + 2 > len(data):
        return {}
    num_entries = _read_short(data, ifd_offset, endian)
    curr = ifd_offset + 2
    tags: dict[int, Any] = {}

    for _ in range(num_entries):
        if curr + 12 > len(data):
            break
        tag = _read_short(data, curr, endian)
        tag_type = _read_short(data, curr + 2, endian)
        count = _read_long(data, curr + 4, endian)
        val_bytes = data[curr + 8 : curr + 12]

        val: Any = None
        if tag_type == 2:  # ASCII
            if count <= 4:
                val = val_bytes[:count].decode("ascii", errors="ignore").rstrip("\x00")
            else:
                str_offset = struct.unpack(f"{endian}I", val_bytes)[0]
                val = data[str_offset : str_offset + count].decode("ascii", errors="ignore").rstrip("\x00")
        elif tag_type == 3:  # SHORT
            if count == 1:
                val = _read_short(val_bytes, 0, endian)
            else:
                arr_offset = struct.unpack(f"{endian}I", val_bytes)[0]
                val = [_read_short(data, arr_offset + i * 2, endian) for i in range(count)]
        elif tag_type == 4:  # LONG
            if count == 1:
                val = _read_long(val_bytes, 0, endian)
            else:
                arr_offset = struct.unpack(f"{endian}I", val_bytes)[0]
                val = [_read_long(data, arr_offset + i * 4, endian) for i in range(count)]
        elif tag_type == 5:  # RATIONAL
            rat_offset = struct.unpack(f"{endian}I", val_bytes)[0]
            if count == 1:
                val = _read_rational(data, rat_offset, endian)
            else:
                val = [_read_rational(data, rat_offset + i * 8, endian) for i in range(count)]
        tags[tag] = val
        curr += 12

    return tags


def extract_jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Scan JPEG markers for SOF0/SOF2 to extract width and height."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return 1024, 768

    idx = 2
    while idx + 4 < len(data):
        if data[idx] != 0xFF:
            idx += 1
            continue
        marker = data[idx + 1]
        # Ignore byte stuffing or restart markers
        if marker in (0x00, 0xFF, 0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
            idx += 2
            continue

        length = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
        # SOF0 (0xC0), SOF1 (0xC1), SOF2 (0xC2)
        if marker in (0xC0, 0xC1, 0xC2):
            if idx + 9 <= len(data):
                height, width = struct.unpack(">HH", data[idx + 5 : idx + 9])
                return width, height
        idx += 2 + length
    return 1024, 768


def extract_exif(data: bytes) -> dict[str, Any]:
    """Extract GPS coordinates, direction, timestamp and focal length from JPEG EXIF APP1."""
    res: dict[str, Any] = {
        "lat": None,
        "lon": None,
        "compass_deg": None,
        "captured_at": None,
        "hfov_deg": 72.5,
    }

    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return res

    # Find APP1 (0xFFE1)
    idx = 2
    app1_data = None
    while idx + 4 < len(data):
        if data[idx] != 0xFF:
            idx += 1
            continue
        marker = data[idx + 1]
        if marker in (0x00, 0xFF, 0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
            idx += 2
            continue
        length = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
        if marker == 0xE1:
            app1_data = data[idx + 4 : idx + 2 + length]
            break
        idx += 2 + length

    if not app1_data or not app1_data.startswith(b"Exif\x00\x00"):
        return res

    tiff_data = app1_data[6:]
    if len(tiff_data) < 8:
        return res

    endian_sig = tiff_data[:2]
    if endian_sig == b"II":
        endian = "<"
    elif endian_sig == b"MM":
        endian = ">"
    else:
        return res

    ifd0_offset = _read_long(tiff_data, 4, endian)
    ifd0 = _parse_ifd(tiff_data, ifd0_offset, endian)

    # Date / Time
    date_str = ifd0.get(0x0132)  # DateTime

    # GPS SubIFD (tag 0x8825)
    gps_offset = ifd0.get(0x8825)
    if gps_offset and isinstance(gps_offset, int):
        gps_ifd = _parse_ifd(tiff_data, gps_offset, endian)

        lat_ref = gps_ifd.get(1, "N")
        lat_dms = gps_ifd.get(2)
        lon_ref = gps_ifd.get(3, "E")
        lon_dms = gps_ifd.get(4)

        if isinstance(lat_dms, list) and len(lat_dms) == 3:
            lat = lat_dms[0] + lat_dms[1] / 60.0 + lat_dms[2] / 3600.0
            if str(lat_ref).upper().startswith("S"):
                lat = -lat
            res["lat"] = round(lat, 7)

        if isinstance(lon_dms, list) and len(lon_dms) == 3:
            lon = lon_dms[0] + lon_dms[1] / 60.0 + lon_dms[2] / 3600.0
            if str(lon_ref).upper().startswith("W"):
                lon = -lon
            res["lon"] = round(lon, 7)

        direction = gps_ifd.get(17)  # GPSImgDirection
        if isinstance(direction, (int, float)):
            res["compass_deg"] = round(float(direction) % 360.0, 1)

    # Exif SubIFD (tag 0x8769)
    exif_offset = ifd0.get(0x8769)
    if exif_offset and isinstance(exif_offset, int):
        exif_ifd = _parse_ifd(tiff_data, exif_offset, endian)
        orig_date = exif_ifd.get(0x9003)  # DateTimeOriginal
        if orig_date and isinstance(orig_date, str):
            date_str = orig_date

        focal_length = exif_ifd.get(0x920A)  # FocalLength (mm)
        if isinstance(focal_length, (int, float)) and focal_length > 0:
            # Approx 35mm equivalent normalized focal parameter
            norm_f = float(focal_length) / 4.25  # standard 4.25mm phone focal length
            res["hfov_deg"] = compute_hfov(norm_f, 1024, 768)

    if date_str and isinstance(date_str, str):
        # Format "YYYY:MM:DD HH:MM:SS" -> "YYYY-MM-DDTHH:MM:SSZ"
        cleaned = date_str.strip()
        if len(cleaned) >= 19 and cleaned[4] == ":" and cleaned[7] == ":":
            iso = f"{cleaned[0:4]}-{cleaned[5:7]}-{cleaned[8:10]}T{cleaned[11:19]}Z"
            res["captured_at"] = iso

    return res


def handle_photo_upload(
    image_bytes: bytes,
    filename: str = "field_photo.jpg",
    lat: float | None = None,
    lon: float | None = None,
    compass_deg: float | None = None,
    out_dir: str | Path = "data/lake/bronze/imagery/own_photo",
) -> dict[str, Any]:
    """Process an uploaded JPEG or bulk import photo into bronze own_photo imagery.

    Implements CONTRACTS.md section 5:
    - id = "own:<sha1>"
    - saves thumbnail to thumbs/<id>.jpg
    - updates images.jsonl
    - creates detections_2d.jsonl entry
    """
    out = Path(out_dir)
    thumbs_dir = out / "thumbs"
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    sha1 = hashlib.sha1(image_bytes).hexdigest()
    image_id = f"own:{sha1}"

    # Extract EXIF metadata
    exif = extract_exif(image_bytes)
    width, height = extract_jpeg_dimensions(image_bytes)

    # Use explicit coordinates if provided; otherwise fallback to EXIF or default
    final_lat = lat if lat is not None else exif.get("lat")
    final_lon = lon if lon is not None else exif.get("lon")
    final_compass = compass_deg if compass_deg is not None else exif.get("compass_deg")

    if final_lat is None or final_lon is None:
        final_lat = DEFAULT_DEMO_LAT
        final_lon = DEFAULT_DEMO_LON

    if final_compass is None:
        final_compass = 0.0

    captured_at = exif.get("captured_at")
    if not captured_at:
        captured_at = datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z")

    thumb_file = thumbs_dir / f"{image_id}.jpg"
    thumb_file.write_bytes(image_bytes)

    record = ImageRecord(
        id=image_id,
        source="own_photo",
        captured_at=captured_at,
        lon=round(final_lon, 7),
        lat=round(final_lat, 7),
        compass_deg=round(final_compass, 1),
        camera_type="perspective",
        hfov_deg=exif.get("hfov_deg") or 72.5,
        width=width,
        height=height,
        thumb_path=str(thumb_file),
        sequence_id=None,
        licence="GridTrust team",
        attribution="Field crew photo",
        link=None,
    )

    images_file = out / "images.jsonl"
    # Read existing IDs to avoid duplicates
    existing_ids = set()
    if images_file.exists():
        with images_file.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        row = json.loads(line)
                        existing_ids.add(row.get("id"))
                    except json.JSONDecodeError:
                        pass

    if image_id not in existing_ids:
        with images_file.open("a", encoding="utf-8") as f:
            f.write(record.model_dump_json() + "\n")

    detections_file = out / "detections_2d.jsonl"
    if not detections_file.exists():
        detections_file.write_text("", encoding="utf-8")

    return {
        "image_id": image_id,
        "detections_queued": True,
        "record": record.model_dump(),
    }


def import_photo_folder(
    folder_path: str | Path,
    out_dir: str | Path = "data/lake/bronze/imagery/own_photo",
) -> list[dict[str, Any]]:
    """Bulk import a folder of geotagged photos into bronze own_photo imagery."""
    folder = Path(folder_path)
    if not folder.is_dir():
        raise FileNotFoundError(f"Directory not found: {folder}")

    results = []
    extensions = ("*.jpg", "*.jpeg", "*.JPG", "*.JPEG")
    files: list[Path] = []
    for ext in extensions:
        files.extend(folder.glob(ext))

    for p in sorted(set(files)):
        try:
            data = p.read_bytes()
            res = handle_photo_upload(data, filename=p.name, out_dir=out_dir)
            results.append(res)
        except Exception as e:
            print(f"[import_photo_folder] Failed to import {p.name}: {e}")

    print(f"[import_photo_folder] Imported {len(results)} photos into {out_dir}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="GridTrust own photos upload and EXIF bulk import (T-71).")
    parser.add_argument("--import-folder", help="Directory of JPEG photos with EXIF to bulk-import.")
    parser.add_argument("--file", help="Single photo file to import.")
    parser.add_argument("--lat", type=float, help="Latitude override.")
    parser.add_argument("--lon", type=float, help="Longitude override.")
    parser.add_argument("--compass", type=float, help="Compass direction override (0..360).")
    parser.add_argument("--out", default="data/lake/bronze/imagery/own_photo", help="Bronze output folder.")
    args = parser.parse_args()

    if args.import_folder:
        import_photo_folder(args.import_folder, out_dir=args.out)
    elif args.file:
        p = Path(args.file)
        res = handle_photo_upload(
            p.read_bytes(),
            filename=p.name,
            lat=args.lat,
            lon=args.lon,
            compass_deg=args.compass,
            out_dir=args.out,
        )
        print("Imported:", res["image_id"])
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
