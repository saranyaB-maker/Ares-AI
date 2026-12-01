import math
from typing import Any, Dict, List, Optional
from app.geospatial.georeferencer import haversine_m


DEFAULT_WEIGHTS = {
    "human_presence": 0.25,
    "damage_severity": 0.25,
    "critical_facility_exposure": 0.20,
    "population_exposure": 0.15,
    "road_accessibility": 0.10,
    "evidence_confidence": 0.05,
}


def classify_priority(score: float) -> str:
    if score >= 80.0:
        return "CRITICAL"
    if score >= 60.0:
        return "HIGH"
    if score >= 30.0:
        return "MODERATE"
    return "LOW"


def calculate_zone_priority(
    factors: Dict[str, Optional[float]],
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Calculate a transparent 0-100 priority score using available factors only.
    When a factor is None (unavailable), do NOT silently assign a favourable value:
    re-normalize over available weights and explicitly disclose missing factors.
    Each available factor value is expected in [0, 100].
    """
    w = dict(DEFAULT_WEIGHTS)
    if weights:
        for k, v in weights.items():
            if k in w and v is not None:
                w[k] = float(v)

    available_weight_sum = 0.0
    weighted_sum = 0.0
    missing_factors: List[str] = []
    factor_contributions: Dict[str, Any] = {}

    for key, weight in w.items():
        val = factors.get(key)
        if val is None:
            missing_factors.append(key)
            factor_contributions[key] = {
                "raw_score": None,
                "configured_weight": weight,
                "effective_weight": 0.0,
                "contribution": 0.0,
                "status": "Unavailable",
            }
        else:
            clamped = max(0.0, min(100.0, float(val)))
            available_weight_sum += weight
            weighted_sum += clamped * weight
            factor_contributions[key] = {
                "raw_score": round(clamped, 1),
                "configured_weight": weight,
                "effective_weight": weight,
                "contribution": round(clamped * weight, 2),
                "status": "Available",
            }

    if available_weight_sum <= 0:
        final_score = 0.0
    else:
        # Re-normalize by available weight sum
        final_score = round(weighted_sum / available_weight_sum, 1)
        for key, info in factor_contributions.items():
            if info["raw_score"] is not None:
                eff_w = info["configured_weight"] / available_weight_sum
                info["effective_weight"] = round(eff_w, 3)
                info["contribution"] = round(info["raw_score"] * eff_w, 1)

    return {
        "priority_score": final_score,
        "risk_category": classify_priority(final_score),
        "weights_used": w,
        "available_weight_coverage_pct": round(available_weight_sum * 100.0, 1),
        "factor_contributions": factor_contributions,
        "missing_factors": missing_factors,
    }


def build_priority_zones(
    incident_lat: Optional[float],
    incident_lon: Optional[float],
    disaster_type: str,
    detections: List[Dict[str, Any]],
    damage_assessments: List[Dict[str, Any]],
    facilities: List[Dict[str, Any]],
    satellite_analyses: List[Dict[str, Any]],
    weights: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """
    Cluster georeferenced evidence into rescue priority zones.
    If no georeferenced points exist yet but incident coordinates exist,
    evaluates the primary incident AOI honestly with missing-factor disclosures.
    """
    if incident_lat is None or incident_lon is None:
        return []

    # Group georeferenced detections into spatial cells (~450m grid)
    cells: Dict[str, Dict[str, Any]] = {}

    def _cell_key(lat: float, lon: float) -> str:
        return f"{round(lat / 0.004) * 0.004:.4f},{round(lon / 0.004) * 0.004:.4f}"

    for det in detections:
        dlat = det.get("latitude")
        dlon = det.get("longitude")
        if dlat is None or dlon is None:
            continue
        key = _cell_key(dlat, dlon)
        if key not in cells:
            cells[key] = {
                "lats": [],
                "lons": [],
                "people": 0,
                "vehicles": 0,
                "confidences": [],
                "evidence_refs": set(),
            }
        c = cells[key]
        c["lats"].append(dlat)
        c["lons"].append(dlon)
        cls_l = str(det.get("object_class", "")).lower()
        if cls_l == "person":
            c["people"] += 1
        elif cls_l in {"car", "truck", "bus", "motorcycle", "boat"}:
            c["vehicles"] += 1
        c["confidences"].append(float(det.get("confidence", 0.5)))
        c["evidence_refs"].add(det.get("source_file", "UAV Evidence"))

    # Add damage points if georeferenced
    for dmg in damage_assessments:
        dlat = dmg.get("latitude") or incident_lat
        dlon = dmg.get("longitude") or incident_lon
        key = _cell_key(dlat, dlon)
        if key not in cells:
            cells[key] = {
                "lats": [dlat],
                "lons": [dlon],
                "people": 0,
                "vehicles": 0,
                "confidences": [],
                "evidence_refs": set(),
            }
        cells[key].setdefault("damages", []).append(dmg)
        cells[key]["evidence_refs"].add(dmg.get("provenance", "Damage Observation")[:60])

    # Ensure primary incident AOI is always evaluated if no cells formed
    if not cells:
        cells["primary"] = {
            "lats": [incident_lat],
            "lons": [incident_lon],
            "people": sum(1 for d in detections if str(d.get("object_class", "")).lower() == "person"),
            "vehicles": sum(1 for d in detections if str(d.get("object_class", "")).lower() in {"car", "truck", "bus"}),
            "confidences": [float(d.get("confidence", 0.5)) for d in detections],
            "evidence_refs": {d.get("source_file", "Evidence") for d in detections} or {"Incident Registration"},
            "damages": damage_assessments,
        }

    # Satellite change factor (if available)
    sat_change_pct = None
    for s in satellite_analyses:
        if s.get("status") == "completed":
            sat_change_pct = float(s.get("change_percentage", 0.0))
            break

    zones: List[Dict[str, Any]] = []
    for idx, (_, cell) in enumerate(cells.items()):
        z_lat = sum(cell["lats"]) / len(cell["lats"])
        z_lon = sum(cell["lons"]) / len(cell["lons"])
        people = cell["people"]
        damages = cell.get("damages", [])

        # 1. Human presence factor (0-100) or None if no UAV visual evidence in cell
        if people > 0:
            human_score = min(100.0, 45.0 + people * 18.0)
        elif cell["vehicles"] > 0:
            human_score = min(65.0, 25.0 + cell["vehicles"] * 10.0)
        elif detections:
            human_score = 15.0
        else:
            human_score = None

        # 2. Damage severity factor
        sev_map = {
            "Possible structural collapse": 95.0,
            "Severe visible damage": 80.0,
            "Minor visible damage": 45.0,
            "Uncertain": 55.0,
            "No visible damage": 10.0,
        }
        if damages:
            dmg_scores = [sev_map.get(d.get("severity", "Uncertain"), 50.0) for d in damages]
            damage_score = max(dmg_scores)
        elif sat_change_pct is not None:
            damage_score = min(85.0, 25.0 + sat_change_pct * 1.4)
        else:
            damage_score = None

        # 3. Critical facility exposure (proximity to critical infrastructure & hazard)
        if facilities:
            nearest_km = min(
                haversine_m(z_lat, z_lon, f["latitude"], f["longitude"]) / 1000.0
                for f in facilities
            )
            # High exposure if facilities are very far (>5km) or right inside affected zone (<0.6km)
            if nearest_km > 6.0:
                facility_exp = 78.0
            elif nearest_km < 0.8:
                facility_exp = 72.0
            else:
                facility_exp = 45.0
        else:
            facility_exp = None

        # 4. Population exposure (not directly measured without census dataset; use satellite/vehicle proxy only if present)
        if sat_change_pct is not None and (people > 0 or cell["vehicles"] > 0):
            pop_exp = min(90.0, 35.0 + sat_change_pct * 0.9 + people * 5.0)
        else:
            pop_exp = None  # Disclosed as unavailable rather than invented!

        # 5. Road accessibility (hazard-adjusted proxy from distance & flood/landslide presence; None if unverified)
        if disaster_type in ("flood", "landslide") and sat_change_pct is not None and sat_change_pct > 15.0:
            road_access_risk = min(92.0, 45.0 + sat_change_pct * 0.9)
            access_label = "Potentially Compromised (Satellite Surface Change)"
        elif facilities:
            nearest_km = min(haversine_m(z_lat, z_lon, f["latitude"], f["longitude"]) / 1000.0 for f in facilities)
            road_access_risk = min(85.0, 20.0 + nearest_km * 7.5)
            access_label = "Unverified (Distance-based risk only)"
        else:
            road_access_risk = None
            access_label = "Unverified"

        # 6. Evidence confidence
        if cell["confidences"]:
            ev_conf = (sum(cell["confidences"]) / len(cell["confidences"])) * 100.0
        elif sat_change_pct is not None:
            ev_conf = 60.0
        else:
            ev_conf = None

        calc = calculate_zone_priority(
            factors={
                "human_presence": human_score,
                "damage_severity": damage_score,
                "critical_facility_exposure": facility_exp,
                "population_exposure": pop_exp,
                "road_accessibility": road_access_risk,
                "evidence_confidence": ev_conf,
            },
            weights=weights,
        )

        # Recommended action based on category & hazard
        cat = calc["risk_category"]
        if cat == "CRITICAL":
            action = f"Immediate UAV/ground rescue reconnaissance & {disaster_type} extraction staging"
        elif cat == "HIGH":
            action = "Prioritize emergency team dispatch and verify road passability"
        elif cat == "MODERATE":
            action = "Schedule secondary assessment and monitor evidence updates"
        else:
            action = "Maintain monitoring; acquire additional UAV/satellite evidence"

        zones.append({
            "zone_code": f"ZONE-{chr(65 + (idx % 26))}{idx // 26 if idx >= 26 else ''}",
            "zone_name": f"Sector {idx + 1} ({z_lat:.4f}, {z_lon:.4f})",
            "latitude": round(z_lat, 6),
            "longitude": round(z_lon, 6),
            "radius_m": 380.0,
            "priority_score": calc["priority_score"],
            "risk_category": cat,
            "weights_json": calc["weights_used"],
            "factors_json": calc["factor_contributions"],
            "missing_factors_json": calc["missing_factors"],
            "detected_people": people,
            "damage_observations": len(damages),
            "accessibility_status": access_label,
            "recommended_action": action,
            "confidence_score": round(ev_conf if ev_conf is not None else 25.0, 1),
            "supporting_evidence_json": sorted(list(cell["evidence_refs"])),
        })

    zones.sort(key=lambda z: z["priority_score"], reverse=True)
    return zones
