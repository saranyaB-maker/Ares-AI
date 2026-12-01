from typing import Any, Dict, Optional
import httpx
from app.config.settings import settings
from app.geospatial.georeferencer import haversine_m


async def compute_rescue_route(
    origin_lat: Optional[float],
    origin_lon: Optional[float],
    dest_lat: Optional[float],
    dest_lon: Optional[float],
) -> Dict[str, Any]:
    """
    Compute route geometry, distance, and duration between origin and destination.
    1. Google Routes API if GOOGLE_MAPS_API_KEY is configured.
    2. OSRM routing fallback.
    3. Straight-line fallback (explicitly labelled) if routing servers are unreachable.
    Never labels any route safe unless road conditions are independently verified.
    """
    if origin_lat is None or origin_lon is None or dest_lat is None or dest_lon is None:
        return {
            "available": False,
            "distance_km": None,
            "duration_min": None,
            "source": "Unavailable (missing coordinates)",
            "geometry": {},
            "safety_note": "Road safety NOT independently verified; route geometry unavailable.",
        }

    # 1. Google Routes API v2
    if settings.GOOGLE_MAPS_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://routes.googleapis.com/directions/v2:computeRoutes",
                    headers={
                        "X-Goog-Api-Key": settings.GOOGLE_MAPS_API_KEY,
                        "X-Goog-FieldMask": "routes.duration,routes.distanceMeters,routes.polyline.geoJsonLinestring",
                    },
                    json={
                        "origin": {"location": {"latLng": {"latitude": origin_lat, "longitude": origin_lon}}},
                        "destination": {"location": {"latLng": {"latitude": dest_lat, "longitude": dest_lon}}},
                        "travelMode": "DRIVE",
                        "polylineEncoding": "GEO_JSON_LINESTRING",
                    },
                )
                data = resp.json()
                routes = data.get("routes") or []
                if routes:
                    r0 = routes[0]
                    dist_m = float(r0.get("distanceMeters", 0))
                    dur_str = str(r0.get("duration", "0s")).rstrip("s")
                    dur_s = float(dur_str) if dur_str else 0.0
                    geom = r0.get("polyline", {}).get("geoJsonLinestring", {})
                    return {
                        "available": True,
                        "distance_km": round(dist_m / 1000.0, 2),
                        "duration_min": round(dur_s / 60.0, 1),
                        "source": "Google Routes API",
                        "geometry": geom,
                        "safety_note": "Suggested route from Google Routes; disaster road passability NOT independently verified.",
                    }
        except Exception:
            pass

    # 2. OSRM fallback
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            url = (
                f"https://router.project-osrm.org/route/v1/driving/"
                f"{origin_lon},{origin_lat};{dest_lon},{dest_lat}"
            )
            resp = await client.get(url, params={"overview": "full", "geometries": "geojson"})
            if resp.status_code == 200:
                data = resp.json()
                if data.get("code") == "Ok" and data.get("routes"):
                    r0 = data["routes"][0]
                    return {
                        "available": True,
                        "distance_km": round(float(r0["distance"]) / 1000.0, 2),
                        "duration_min": round(float(r0["duration"]) / 60.0, 1),
                        "source": "OSRM OpenStreetMap Routing Fallback",
                        "geometry": r0["geometry"],
                        "safety_note": "Suggested OSRM route; road damage/flooding NOT verified — field check required.",
                    }
    except Exception:
        pass

    # 3. Straight-line fallback
    dist_km = round(haversine_m(origin_lat, origin_lon, dest_lat, dest_lon) / 1000.0, 2)
    est_min = round((dist_km / 28.0) * 60.0, 1)  # conservative disaster speed 28 km/h
    return {
        "available": True,
        "distance_km": dist_km,
        "duration_min": est_min,
        "source": "Estimated Straight-Line Fallback (Routing API unavailable)",
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [round(origin_lon, 6), round(origin_lat, 6)],
                [round(dest_lon, 6), round(dest_lat, 6)],
            ],
        },
        "safety_note": "Straight-line vector fallback only; road passability and detours NOT verified.",
    }
