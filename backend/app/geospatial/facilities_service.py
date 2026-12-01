from typing import Any, Dict, List, Optional
import httpx
from app.config.settings import settings
from app.geospatial.georeferencer import haversine_m


async def discover_nearby_facilities(
    lat: Optional[float],
    lon: Optional[float],
    radius_m: int = 8000,
) -> List[Dict[str, Any]]:
    """
    Discover nearby emergency facilities (hospitals, fire stations, clinics, shelters).
    Uses Google Places API if GOOGLE_MAPS_API_KEY is configured, else OpenStreetMap Overpass API.
    Never invents facility availability (beds, crews, ambulances).
    """
    if lat is None or lon is None:
        return []

    facilities: List[Dict[str, Any]] = []

    # 1. Google Places API (New Places Nearby Search or legacy nearbysearch)
    if settings.GOOGLE_MAPS_API_KEY:
        place_types = [
            ("hospital", "hospital"),
            ("fire_station", "fire_station"),
            ("police", "police"),
            ("local_government_office", "shelter"),
        ]
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                for gtype, ftype in place_types:
                    resp = await client.get(
                        "https://maps.googleapis.com/maps/api/place/nearbysearch/json",
                        params={
                            "location": f"{lat},{lon}",
                            "radius": radius_m,
                            "type": gtype,
                            "key": settings.GOOGLE_MAPS_API_KEY,
                        },
                    )
                    data = resp.json()
                    for item in (data.get("results") or [])[:6]:
                        loc = item.get("geometry", {}).get("location", {})
                        flat = loc.get("lat")
                        flon = loc.get("lng")
                        if flat is None or flon is None:
                            continue
                        dist_km = round(haversine_m(lat, lon, flat, flon) / 1000.0, 2)
                        facilities.append({
                            "name": item.get("name", f"Unnamed {ftype}"),
                            "facility_type": ftype,
                            "latitude": float(flat),
                            "longitude": float(flon),
                            "address": item.get("vicinity", "Address unavailable"),
                            "distance_km": dist_km,
                            "travel_time_min": round(dist_km * 2.4, 1),
                            "source": "Google Places API",
                            "availability_note": "Facility existence mapped; bed/ambulance availability NOT verified",
                        })
            if facilities:
                return _deduplicate_facilities(facilities)
        except Exception:
            pass

    # 2. OpenStreetMap Overpass API fallback
    overpass_query = f"""
    [out:json][timeout:10];
    (
      node["amenity"~"hospital|clinic|fire_station|police|shelter|social_facility"](around:{radius_m},{lat},{lon});
      way["amenity"~"hospital|clinic|fire_station|police|shelter"](around:{radius_m},{lat},{lon});
    );
    out center 25;
    """
    try:
        async with httpx.AsyncClient(
            timeout=12.0,
            headers={"User-Agent": "ARES-AI-Disaster-Prototype/1.0"},
        ) as client:
            resp = await client.post(
                "https://overpass-api.de/api/interpreter",
                data={"data": overpass_query},
            )
            if resp.status_code == 200:
                elements = resp.json().get("elements", [])
                for el in elements:
                    tags = el.get("tags", {})
                    flat = el.get("lat") or (el.get("center") or {}).get("lat")
                    flon = el.get("lon") or (el.get("center") or {}).get("lon")
                    if flat is None or flon is None:
                        continue
                    amenity = tags.get("amenity", "clinic")
                    ftype = {
                        "hospital": "hospital",
                        "clinic": "clinic",
                        "fire_station": "fire_station",
                        "police": "police",
                        "shelter": "shelter",
                        "social_facility": "shelter",
                    }.get(amenity, "clinic")
                    name = tags.get("name") or f"OSM {ftype.replace('_', ' ').title()}"
                    addr_parts = [tags.get("addr:street"), tags.get("addr:city")]
                    addr = ", ".join([p for p in addr_parts if p]) or "OpenStreetMap coordinates only"
                    dist_km = round(haversine_m(lat, lon, float(flat), float(flon)) / 1000.0, 2)
                    facilities.append({
                        "name": name,
                        "facility_type": ftype,
                        "latitude": float(flat),
                        "longitude": float(flon),
                        "address": addr,
                        "distance_km": dist_km,
                        "travel_time_min": round(dist_km * 2.5, 1),
                        "source": "OpenStreetMap Overpass API",
                        "availability_note": "OSM facility presence only; real-time capacity/availability NOT verified",
                    })
    except Exception:
        pass

    return _deduplicate_facilities(facilities)[:20]


def _deduplicate_facilities(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    out = []
    for f in sorted(items, key=lambda x: x.get("distance_km") or 9999):
        key = (f["name"].lower().strip(), round(f["latitude"], 3), round(f["longitude"], 3))
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out
