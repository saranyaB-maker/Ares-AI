from typing import Any, Dict, List
from app.geospatial.georeferencer import haversine_m


def analyze_rescue_gaps(
    zones: List[Dict[str, Any]],
    facilities: List[Dict[str, Any]],
    resources: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    RESCUE GAP RADAR:
    Identify high-priority disaster zones lacking adequate coverage from nearby
    emergency facilities, accessible roads, or staged rescue resources.
    Never claims a hospital has available beds, ambulances, or crews unless verified.
    """
    gaps: List[Dict[str, Any]] = []
    available_res_count = sum(int(r.get("available_quantity", 0)) for r in resources)

    for z in zones:
        z_lat = z["latitude"]
        z_lon = z["longitude"]
        p_score = float(z.get("priority_score", 0.0))

        nearest_fac = None
        nearest_km = None
        hospitals_within_5km = 0
        fire_within_5km = 0

        for f in facilities:
            d_km = haversine_m(z_lat, z_lon, f["latitude"], f["longitude"]) / 1000.0
            if nearest_km is None or d_km < nearest_km:
                nearest_km = d_km
                nearest_fac = f
            if d_km <= 5.0:
                if f["facility_type"] in ("hospital", "clinic"):
                    hospitals_within_5km += 1
                elif f["facility_type"] == "fire_station":
                    fire_within_5km += 1

        flags: List[str] = []
        gap_components = 0.0

        # Distance & facility coverage gap
        if nearest_km is None:
            flags.append("No mapped emergency facilities within search radius")
            gap_components += 38.0
        else:
            if nearest_km > 6.0:
                flags.append(f"Far from nearest emergency facility ({nearest_km:.1f} km)")
                gap_components += min(35.0, nearest_km * 4.0)
            elif nearest_km > 3.0:
                flags.append(f"Moderate distance to nearest facility ({nearest_km:.1f} km)")
                gap_components += 18.0
            if hospitals_within_5km == 0:
                flags.append("No hospital/clinic mapped within 5 km")
                gap_components += 15.0
            if fire_within_5km == 0:
                flags.append("No fire/rescue station mapped within 5 km")
                gap_components += 10.0

        # Accessibility / uncertainty gap
        access_str = str(z.get("accessibility_status", "Unverified")).lower()
        if "compromised" in access_str or "blocked" in access_str:
            flags.append("Potentially inaccessible due to surface hazard/road disruption")
            gap_components += 22.0
        elif "unverified" in access_str:
            flags.append("Road passability unverified — requires field/UAV route check")
            gap_components += 10.0

        # Resource shortage gap
        if available_res_count == 0:
            flags.append("Zero available rescue/medical resources currently logged for incident")
            gap_components += 18.0
        elif p_score >= 70 and available_res_count < 2:
            flags.append("Possible resource shortage relative to high-priority demand")
            gap_components += 12.0

        # Missing evidence gap
        if z.get("missing_factors_json"):
            flags.append(f"Incomplete evidence ({len(z['missing_factors_json'])} unmeasured factor(s))")
            gap_components += 8.0

        # Combine priority severity + coverage deficit into 0-100 Rescue Gap Score
        gap_score = round(min(100.0, (p_score * 0.42) + (gap_components * 0.72)), 1)
        if gap_score >= 75.0:
            gap_cat = "SEVERE GAP"
        elif gap_score >= 55.0:
            gap_cat = "ELEVATED GAP"
        elif gap_score >= 30.0:
            gap_cat = "MODERATE GAP"
        else:
            gap_cat = "ADEQUATELY COVERED"

        rationale = (
            f"Priority {p_score:.1f}/100 ({z.get('risk_category')}). "
            + (f"Nearest mapped facility: {nearest_fac['name']} ({nearest_km:.2f} km). " if nearest_fac else "No mapped facilities nearby. ")
            + ("Key flags: " + "; ".join(flags) if flags else "No acute coverage gaps detected.")
        )

        gaps.append({
            "zone_id": z.get("id"),
            "zone_name": z.get("zone_name"),
            "latitude": z_lat,
            "longitude": z_lon,
            "gap_score": gap_score,
            "gap_category": gap_cat,
            "nearest_facility_name": nearest_fac["name"] if nearest_fac else None,
            "nearest_facility_km": round(nearest_km, 2) if nearest_km is not None else None,
            "road_access_status": z.get("accessibility_status", "Unverified"),
            "flags_json": flags,
            "rationale": rationale,
            "availability_disclaimer": "Facility presence does not verify bed, ambulance, or crew availability.",
        })

    gaps.sort(key=lambda g: g["gap_score"], reverse=True)
    return gaps
