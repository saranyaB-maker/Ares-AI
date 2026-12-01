import math
from typing import Any, Dict, List, Optional, Tuple


EARTH_RADIUS_M = 6378137.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_M * c


def project_pixel_to_ground(
    uav_lat: float,
    uav_lon: float,
    altitude_m: float,
    image_width: int,
    image_height: int,
    pixel_x: float,
    pixel_y: float,
    focal_length_mm: float = 24.0,
    sensor_width_mm: float = 36.0,
    pitch_deg: float = -90.0,
    roll_deg: float = 0.0,
    yaw_deg: float = 0.0,
) -> Dict[str, Any]:
    """
    Project an image pixel coordinate onto a flat horizontal ground plane below the UAV.

    Assumptions documented:
    - Flat terrain at elevation (UAV_altitude - altitude_m)
    - Pinhole camera model with zero lens distortion
    - pitch_deg = -90 means nadir (straight down); -45 means 45 deg below horizon forward
    - yaw_deg = 0 means North, 90 East, 180 South, 270 West
    - Returns Estimated Projection or Location Unavailable if ray points above horizon.
    """
    if altitude_m <= 0 or image_width <= 0 or image_height <= 0 or focal_length_mm <= 0 or sensor_width_mm <= 0:
        return {
            "latitude": None,
            "longitude": None,
            "georef_method": "Insufficient camera/altitude parameters",
            "location_quality": "Location Unavailable",
            "offset_north_m": None,
            "offset_east_m": None,
        }

    # Focal length in pixels
    fx = (focal_length_mm / sensor_width_mm) * float(image_width)
    fy = fx

    # Normalized camera ray in camera frame:
    # +x_cam = right in image, +y_cam = down in image, +z_cam = optical axis (forward)
    cx = image_width / 2.0
    cy = image_height / 2.0
    u = (pixel_x - cx) / fx
    v = (pixel_y - cy) / fy

    # Camera ray in camera frame (forward = +z, right = +x, down = +y)
    # At nadir (pitch = -90 deg), optical axis points straight down (-Z_world / Down).
    # Rotate from camera frame to local NED (North, East, Down) frame:
    # First align camera optical axis (+z_cam) with +North when pitch=0, yaw=0:
    # In body-level frame (pitch=0, roll=0, yaw=0):
    #   forward (North) = z_cam, right (East) = x_cam, down = y_cam
    # Apply pitch around East axis: pitch_deg < 0 pitches nose/camera DOWN.
    # For camera tilted by pitch_deg (e.g. -90 is straight down):
    pitch = math.radians(pitch_deg)
    roll = math.radians(roll_deg)
    yaw = math.radians(yaw_deg)

    # Apply roll around optical axis (+z_cam):
    x1 = u * math.cos(roll) - v * math.sin(roll)
    y1 = u * math.sin(roll) + v * math.cos(roll)
    z1 = 1.0

    # Map to pitch=0, yaw=0 local frame (forward, right, down):
    # Before pitch: forward = z1, right = x1, down = y1
    # Pitch rotation by angle theta = -pitch_deg downwards (so pitch=-90 -> tilt_down=+90 deg):
    tilt_down = -pitch  # positive means looking downward from horizon
    forward_lvl = z1 * math.cos(tilt_down) - y1 * math.sin(tilt_down)
    down_lvl = z1 * math.sin(tilt_down) + y1 * math.cos(tilt_down)
    right_lvl = x1

    if down_lvl <= 1e-4:
        return {
            "latitude": None,
            "longitude": None,
            "georef_method": "Camera ray does not intersect ground plane (above horizon)",
            "location_quality": "Location Unavailable",
            "offset_north_m": None,
            "offset_east_m": None,
        }

    # Scale ray so vertical component equals altitude_m
    scale = altitude_m / down_lvl
    fwd_m = forward_lvl * scale
    right_m = right_lvl * scale

    # Rotate by yaw (clockwise from North)
    north_m = fwd_m * math.cos(yaw) - right_m * math.sin(yaw)
    east_m = fwd_m * math.sin(yaw) + right_m * math.cos(yaw)

    # Convert NED offsets to WGS84 delta lat/lon
    dlat = math.degrees(north_m / EARTH_RADIUS_M)
    cos_lat = max(1e-6, math.cos(math.radians(uav_lat)))
    dlon = math.degrees(east_m / (EARTH_RADIUS_M * cos_lat))

    return {
        "latitude": round(uav_lat + dlat, 7),
        "longitude": round(uav_lon + dlon, 7),
        "georef_method": "Pinhole Camera Ground-Plane Projection (NED Euler)",
        "location_quality": "Estimated Projection",
        "offset_north_m": round(north_m, 2),
        "offset_east_m": round(east_m, 2),
        "ground_sample_distance_cm": round((altitude_m / fx) * 100.0, 2),
    }


def georeference_detection(
    exif_meta: Dict[str, Any],
    image_width: Optional[int],
    image_height: Optional[int],
    bbox_x1: float,
    bbox_y1: float,
    bbox_x2: float,
    bbox_y2: float,
    coverage_polygon: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Determine ground coordinates for a detection without fabricating GPS.
    Follows strict 4-tier location quality hierarchy:
    1. Verified Metadata
    2. Estimated Projection
    3. User-Provided Reference
    4. Location Unavailable
    """
    gps_lat = exif_meta.get("gps_lat")
    gps_lon = exif_meta.get("gps_lon")
    altitude_m = exif_meta.get("altitude_m")
    focal_mm = exif_meta.get("focal_length_mm") or 24.0
    pitch_deg = exif_meta.get("pitch_deg")
    roll_deg = exif_meta.get("roll_deg", 0.0)
    yaw_deg = exif_meta.get("yaw_deg", 0.0)

    cx = (bbox_x1 + bbox_x2) / 2.0
    cy = (bbox_y1 + bbox_y2) / 2.0

    # If full UAV GNSS + altitude + image dims are present, run pinhole projection
    if (
        gps_lat is not None
        and gps_lon is not None
        and altitude_m is not None
        and altitude_m > 0
        and image_width
        and image_height
    ):
        proj = project_pixel_to_ground(
            uav_lat=float(gps_lat),
            uav_lon=float(gps_lon),
            altitude_m=float(altitude_m),
            image_width=int(image_width),
            image_height=int(image_height),
            pixel_x=cx,
            pixel_y=cy,
            focal_length_mm=float(focal_mm),
            pitch_deg=float(pitch_deg) if pitch_deg is not None else -90.0,
            roll_deg=float(roll_deg or 0.0),
            yaw_deg=float(yaw_deg or 0.0),
        )
        if proj["latitude"] is not None:
            return proj

    # If image has verified EXIF GPS (without altitude/orientation), use Verified Metadata of image frame
    if gps_lat is not None and gps_lon is not None:
        return {
            "latitude": round(float(gps_lat), 7),
            "longitude": round(float(gps_lon), 7),
            "georef_method": "Image EXIF GNSS Frame Position (altitude/gimbal angles unavailable for pixel offset)",
            "location_quality": "Verified Metadata",
        }

    # Check user-provided coverage polygon reference
    if coverage_polygon and isinstance(coverage_polygon, dict):
        center = coverage_polygon.get("center")
        if center and len(center) == 2:
            return {
                "latitude": round(float(center[0]), 7),
                "longitude": round(float(center[1]), 7),
                "georef_method": "User-Selected Map Coverage Area Reference",
                "location_quality": "User-Provided Reference",
            }

    return {
        "latitude": None,
        "longitude": None,
        "georef_method": "Insufficient GNSS/EXIF or map reference metadata",
        "location_quality": "Location Unavailable",
    }


def evaluate_georef_accuracy(samples: List[Dict[str, float]]) -> Dict[str, Any]:
    """
    Evaluate positional errors against supplied ground truth coordinates.
    Each sample: {est_lat, est_lon, gt_lat, gt_lon}.
    Never claims 10-metre accuracy without validation.
    """
    if not samples:
        return {
            "validated": False,
            "sample_count": 0,
            "mean_error_m": None,
            "max_error_m": None,
            "min_error_m": None,
            "within_10m_pct": None,
            "meets_10m_target": False,
            "errors_m": [],
            "note": "No ground-truth samples supplied. 10-metre target unverified.",
        }

    errors: List[float] = []
    for s in samples:
        err = haversine_m(s["est_lat"], s["est_lon"], s["gt_lat"], s["gt_lon"])
        errors.append(round(err, 2))

    mean_err = sum(errors) / len(errors)
    within_10 = sum(1 for e in errors if e <= 10.0)
    within_10_pct = (within_10 / len(errors)) * 100.0

    # Distribution buckets
    buckets = {
        "0-5m": sum(1 for e in errors if e <= 5.0),
        "5-10m": sum(1 for e in errors if 5.0 < e <= 10.0),
        "10-25m": sum(1 for e in errors if 10.0 < e <= 25.0),
        ">25m": sum(1 for e in errors if e > 25.0),
    }

    return {
        "validated": True,
        "sample_count": len(errors),
        "mean_error_m": round(mean_err, 2),
        "max_error_m": round(max(errors), 2),
        "min_error_m": round(min(errors), 2),
        "within_10m_pct": round(within_10_pct, 1),
        "meets_10m_target": mean_err <= 10.0,
        "errors_m": errors,
        "distribution": buckets,
        "note": (
            f"Mean positional error {mean_err:.2f}m across {len(errors)} ground-truth point(s). "
            + ("Meets 10m target." if mean_err <= 10.0 else "Exceeds 10m target; calibrate gimbal/DEM.")
        ),
    }
