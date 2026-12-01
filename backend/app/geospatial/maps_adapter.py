import time
from typing import Any, Dict, Optional, Tuple
import httpx
from app.config.settings import settings

_GEO_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHE_TTL_SEC = 600.0

# Priority operational focus corridor: Chennai, Bangalore, Salem
FOCUS_AREA_PRESETS: list[Dict[str, Any]] = [
    {"name": "chennai", "label": "Chennai, Tamil Nadu, India", "latitude": 13.0827, "longitude": 80.2707},
    {"name": "adyar, chennai", "label": "Adyar, Chennai, Tamil Nadu, India", "latitude": 13.0012, "longitude": 80.2565},
    {"name": "velachery, chennai", "label": "Velachery, Chennai, Tamil Nadu, India", "latitude": 12.9756, "longitude": 80.2207},
    {"name": "bangalore", "label": "Bengaluru (Bangalore), Karnataka, India", "latitude": 12.9716, "longitude": 77.5946},
    {"name": "bengaluru", "label": "Bengaluru (Bangalore), Karnataka, India", "latitude": 12.9716, "longitude": 77.5946},
    {"name": "whitefield, bangalore", "label": "Whitefield, Bengaluru, Karnataka, India", "latitude": 12.9698, "longitude": 77.7500},
    {"name": "salem", "label": "Salem, Tamil Nadu, India", "latitude": 11.6643, "longitude": 78.1460},
    {"name": "yercaud, salem", "label": "Yercaud, Salem District, Tamil Nadu, India", "latitude": 11.7753, "longitude": 78.2093},
    {"name": "mettur, salem", "label": "Mettur, Salem District, Tamil Nadu, India", "latitude": 11.7863, "longitude": 77.8008},
]


async def geocode_location(
    location_name: str,
    lat_override: Optional[float] = None,
    lon_override: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Resolve geographic coordinates for a disaster location.
    Priority:
    1. Explicit map pin / device coordinates if provided.
    2. Google Geocoding API if GOOGLE_MAPS_API_KEY is configured.
    3. OpenStreetMap Nominatim API fallback.
    Never invents fake coordinates if resolution fails.
    """
    if lat_override is not None and lon_override is not None:
        return {
            "latitude": round(float(lat_override), 6),
            "longitude": round(float(lon_override), 6),
            "formatted_address": location_name,
            "source": "Map Pin / User Coordinate Selection",
            "resolved": True,
        }

    cache_key = location_name.strip().lower()
    for preset in FOCUS_AREA_PRESETS:
        if preset["name"] == cache_key or cache_key in preset["name"]:
            return {
                "latitude": preset["latitude"],
                "longitude": preset["longitude"],
                "formatted_address": preset["label"],
                "source": "Focus Corridor Reference (Chennai-Bangalore-Salem)",
                "resolved": True,
            }

    now_m = time.monotonic()
    if cache_key in _GEO_CACHE:
        ts, cached_val = _GEO_CACHE[cache_key]
        if now_m - ts < _CACHE_TTL_SEC:
            return dict(cached_val)

    # 1. Google Geocoding API
    if settings.GOOGLE_MAPS_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={"address": location_name, "key": settings.GOOGLE_MAPS_API_KEY},
                )
                data = resp.json()
                if data.get("status") == "OK" and data.get("results"):
                    top = data["results"][0]
                    loc = top["geometry"]["location"]
                    res = {
                        "latitude": round(float(loc["lat"]), 6),
                        "longitude": round(float(loc["lng"]), 6),
                        "formatted_address": top.get("formatted_address", location_name),
                        "source": "Google Geocoding API",
                        "resolved": True,
                    }
                    _GEO_CACHE[cache_key] = (now_m, res)
                    return res
        except Exception:
            pass

    # 2. OpenStreetMap Nominatim fallback
    try:
        async with httpx.AsyncClient(
            timeout=8.0,
            headers={"User-Agent": "ARES-AI-Disaster-Prototype/1.0"},
        ) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": location_name, "format": "json", "limit": 1},
            )
            results = resp.json()
            if isinstance(results, list) and results:
                top = results[0]
                res = {
                    "latitude": round(float(top["lat"]), 6),
                    "longitude": round(float(top["lon"]), 6),
                    "formatted_address": top.get("display_name", location_name),
                    "source": "OpenStreetMap Nominatim Fallback",
                    "resolved": True,
                }
                _GEO_CACHE[cache_key] = (now_m, res)
                return res
    except Exception:
        pass

    return {
        "latitude": None,
        "longitude": None,
        "formatted_address": location_name,
        "source": "Geocoding Unavailable",
        "resolved": False,
    }


async def search_location_suggestions(query: str, limit: int = 5) -> list[Dict[str, Any]]:
    """Autocomplete / search location candidates prioritized for Chennai, Bangalore, and Salem."""
    q = query.strip()
    if len(q) < 2:
        return []

    ql = q.lower()
    preset_hits = [
        {
            "label": p["label"],
            "latitude": p["latitude"],
            "longitude": p["longitude"],
            "source": "Focus Corridor (Chennai-Bangalore-Salem)",
        }
        for p in FOCUS_AREA_PRESETS
        if ql in p["name"] or ql in p["label"].lower()
    ]
    if preset_hits:
        # Deduplicate by label
        seen = set()
        unique_hits = []
        for h in preset_hits:
            if h["label"] not in seen:
                seen.add(h["label"])
                unique_hits.append(h)
        if len(unique_hits) >= 2 or ql in ("chennai", "bangalore", "bengaluru", "salem"):
            return unique_hits[:limit]

    if settings.GOOGLE_MAPS_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={"address": q, "key": settings.GOOGLE_MAPS_API_KEY},
                )
                data = r.json()
                out = []
                for item in (data.get("results") or [])[:limit]:
                    loc = item.get("geometry", {}).get("location", {})
                    if "lat" in loc and "lng" in loc:
                        out.append({
                            "label": item.get("formatted_address", q),
                            "latitude": round(float(loc["lat"]), 6),
                            "longitude": round(float(loc["lng"]), 6),
                            "source": "Google Geocoding API",
                        })
                if out:
                    return out
        except Exception:
            pass

    try:
        async with httpx.AsyncClient(
            timeout=6.0,
            headers={"User-Agent": "ARES-AI-Disaster-Prototype/1.0"},
        ) as client:
            r = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": q,
                    "format": "json",
                    "limit": limit,
                    "countrycodes": "in",
                    "viewbox": "77.0,13.5,80.6,11.3",
                },
            )
            results = r.json()
            if isinstance(results, list):
                return [
                    {
                        "label": item.get("display_name", q),
                        "latitude": round(float(item["lat"]), 6),
                        "longitude": round(float(item["lon"]), 6),
                        "source": "OpenStreetMap Nominatim",
                    }
                    for item in results
                    if "lat" in item and "lon" in item
                ]
    except Exception:
        pass

    return []


async def fetch_weather_context(lat: Optional[float], lon: Optional[float]) -> Dict[str, Any]:
    """
    Fetch current weather context for operational awareness.
    Uses OpenWeatherMap if key is configured, otherwise Open-Meteo (free, no key).
    """
    if lat is None or lon is None:
        return {"available": False, "source": "Unavailable (no coordinates)"}

    if settings.OPENWEATHER_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(
                    "https://api.openweathermap.org/data/2.5/weather",
                    params={"lat": lat, "lon": lon, "appid": settings.OPENWEATHER_API_KEY, "units": "metric"},
                )
                if r.status_code == 200:
                    d = r.json()
                    return {
                        "available": True,
                        "source": "OpenWeatherMap",
                        "temperature_c": d.get("main", {}).get("temp"),
                        "wind_speed_ms": d.get("wind", {}).get("speed"),
                        "humidity_pct": d.get("main", {}).get("humidity"),
                        "condition": (d.get("weather") or [{}])[0].get("description", "Unknown"),
                    }
        except Exception:
            pass

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            r = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code",
                },
            )
            if r.status_code == 200:
                cur = r.json().get("current", {})
                return {
                    "available": True,
                    "source": "Open-Meteo Live Weather",
                    "temperature_c": cur.get("temperature_2m"),
                    "wind_speed_kmh": cur.get("wind_speed_10m"),
                    "humidity_pct": cur.get("relative_humidity_2m"),
                    "precipitation_mm": cur.get("precipitation"),
                    "observed_at": cur.get("time"),
                }
    except Exception:
        pass

    return {"available": False, "source": "Weather API Unavailable"}
