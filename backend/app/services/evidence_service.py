import csv
import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from PIL import Image, ExifTags


ALLOWED_EXTENSIONS = {
    ".jpg": "image",
    ".jpeg": "image",
    ".png": "image",
    ".webp": "image",
    ".mp4": "video",
    ".mov": "video",
    ".avi": "video",
    ".csv": "csv",
    ".geojson": "geojson",
}


def validate_file_extension(filename: str) -> Tuple[str, str]:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS.keys()))}"
        )
    return ext, ALLOWED_EXTENSIONS[ext]


def _ratio_to_float(val: Any) -> Optional[float]:
    try:
        if hasattr(val, "numerator") and hasattr(val, "denominator"):
            return float(val.numerator) / float(val.denominator) if val.denominator else None
        if isinstance(val, tuple) and len(val) == 2:
            return float(val[0]) / float(val[1]) if val[1] else None
        return float(val)
    except Exception:
        return None


def _dms_to_decimal(dms: Any, ref: Optional[str]) -> Optional[float]:
    try:
        if not dms or len(dms) < 3:
            return None
        d = _ratio_to_float(dms[0])
        m = _ratio_to_float(dms[1])
        s = _ratio_to_float(dms[2])
        if d is None or m is None or s is None:
            return None
        dec = d + m / 60.0 + s / 3600.0
        if ref in ("S", "W", b"S", b"W"):
            dec = -abs(dec)
        return round(dec, 7)
    except Exception:
        return None


def extract_image_metadata(file_path: Path) -> Dict[str, Any]:
    """
    Extract real EXIF metadata and image dimensions without inventing GPS coordinates.
    """
    meta: Dict[str, Any] = {
        "width": None,
        "height": None,
        "gps_lat": None,
        "gps_lon": None,
        "altitude_m": None,
        "camera_make": None,
        "camera_model": None,
        "capture_timestamp": None,
        "focal_length_mm": None,
        "metadata_status": "unavailable",
        "exif_raw": {},
    }

    try:
        with Image.open(file_path) as img:
            meta["width"], meta["height"] = img.size
            exif_data = img.getexif()
            if not exif_data:
                meta["metadata_status"] = "dimensions_only"
                return meta

            parsed: Dict[str, Any] = {}
            for tag_id, value in exif_data.items():
                tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                if tag_name == "GPSInfo":
                    continue
                if isinstance(value, bytes):
                    try:
                        value = value.decode("utf-8", errors="ignore")
                    except Exception:
                        value = str(value)
                parsed[tag_name] = str(value)[:200]

            meta["camera_make"] = parsed.get("Make")
            meta["camera_model"] = parsed.get("Model")
            meta["capture_timestamp"] = parsed.get("DateTimeOriginal") or parsed.get("DateTime")

            # Check focal length in Exif IFD
            try:
                exif_ifd = exif_data.get_ifd(ExifTags.IFD.Exif)
                if exif_ifd:
                    for k, v in exif_ifd.items():
                        tname = ExifTags.TAGS.get(k, str(k))
                        if tname == "DateTimeOriginal" and not meta["capture_timestamp"]:
                            meta["capture_timestamp"] = str(v)
                        elif tname == "FocalLength":
                            fl = _ratio_to_float(v)
                            if fl:
                                meta["focal_length_mm"] = round(fl, 2)
            except Exception:
                pass

            # GPS IFD
            try:
                gps_ifd = exif_data.get_ifd(ExifTags.IFD.GPSInfo)
            except Exception:
                gps_ifd = None

            if gps_ifd:
                gps_parsed: Dict[str, Any] = {}
                for k, v in gps_ifd.items():
                    gname = ExifTags.GPSTAGS.get(k, str(k))
                    gps_parsed[gname] = v

                lat = _dms_to_decimal(gps_parsed.get("GPSLatitude"), gps_parsed.get("GPSLatitudeRef"))
                lon = _dms_to_decimal(gps_parsed.get("GPSLongitude"), gps_parsed.get("GPSLongitudeRef"))
                alt = _ratio_to_float(gps_parsed.get("GPSAltitude"))
                if alt is not None and gps_parsed.get("GPSAltitudeRef") == 1:
                    alt = -alt

                meta["gps_lat"] = lat
                meta["gps_lon"] = lon
                meta["altitude_m"] = round(alt, 2) if alt is not None else None
                parsed["GPSLatitude"] = str(lat) if lat is not None else None
                parsed["GPSLongitude"] = str(lon) if lon is not None else None
                parsed["GPSAltitude_m"] = str(meta["altitude_m"]) if meta["altitude_m"] is not None else None

            meta["exif_raw"] = parsed
            if meta["gps_lat"] is not None and meta["gps_lon"] is not None:
                meta["metadata_status"] = "verified_exif"
            elif any([meta["camera_make"], meta["camera_model"], meta["capture_timestamp"]]):
                meta["metadata_status"] = "partial_exif"
            else:
                meta["metadata_status"] = "dimensions_only"
    except Exception as exc:
        meta["exif_raw"] = {"error": str(exc)}
        meta["metadata_status"] = "unavailable"

    return meta


def parse_flight_csv(file_path: Path) -> Dict[str, Any]:
    rows = []
    try:
        with open(file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                if idx >= 500:
                    break
                rows.append(dict(row))
        lat_val = None
        lon_val = None
        alt_val = None
        if rows:
            first = {k.lower().strip(): v for k, v in rows[0].items() if k}
            for lk in ("lat", "latitude", "gps_lat"):
                if lk in first and first[lk]:
                    try:
                        lat_val = float(first[lk])
                    except ValueError:
                        pass
            for lk in ("lon", "lng", "longitude", "gps_lon"):
                if lk in first and first[lk]:
                    try:
                        lon_val = float(first[lk])
                    except ValueError:
                        pass
            for ak in ("alt", "altitude", "altitude_m"):
                if ak in first and first[ak]:
                    try:
                        alt_val = float(first[ak])
                    except ValueError:
                        pass
        return {
            "row_count": len(rows),
            "columns": list(rows[0].keys()) if rows else [],
            "sample_rows": rows[:5],
            "gps_lat": lat_val,
            "gps_lon": lon_val,
            "altitude_m": alt_val,
            "metadata_status": "verified_exif" if (lat_val is not None and lon_val is not None) else "partial_exif",
        }
    except Exception as exc:
        return {"error": str(exc), "metadata_status": "unavailable"}


def parse_geojson_file(file_path: Path) -> Dict[str, Any]:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        features = data.get("features", []) if isinstance(data, dict) else []
        return {
            "type": data.get("type", "Unknown"),
            "feature_count": len(features),
            "metadata_status": "verified_exif" if features else "partial_exif",
            "geojson": data,
        }
    except Exception as exc:
        return {"error": str(exc), "metadata_status": "unavailable"}
