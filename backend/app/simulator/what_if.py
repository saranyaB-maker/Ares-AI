from typing import Any, Dict, List, Optional
from app.geospatial.georeferencer import haversine_m


def _simulate_strategy(
    strategy: str,
    zones: List[Dict[str, Any]],
    gaps_by_zone: Dict[str, Dict[str, Any]],
    rescue_teams: int,
    ambulances: int,
    supply_units: int,
    start_lat: Optional[float],
    start_lon: Optional[float],
) -> Dict[str, Any]:
    if strategy == "priority_first":
        ordered = sorted(zones, key=lambda z: z.get("priority_score", 0.0), reverse=True)
        strategy_label = "Scenario A: Highest Priority First"
    elif strategy == "rescue_gap_first":
        ordered = sorted(
            zones,
            key=lambda z: (gaps_by_zone.get(z.get("zone_name", ""), {}).get("gap_score", 0.0), z.get("priority_score", 0.0)),
            reverse=True,
        )
        strategy_label = "Scenario B: Largest Rescue Gap First"
    else:
        ordered = sorted(
            zones,
            key=lambda z: (
                1 if "compromised" in str(z.get("accessibility_status", "")).lower() else 0,
                z.get("priority_score", 0.0),
            ),
            reverse=True,
        )
        strategy_label = "Scenario C: Difficult Accessibility Priority"

    rem_teams = rescue_teams
    rem_amb = ambulances
    rem_sup = supply_units

    allocations: List[Dict[str, Any]] = []
    uncovered: List[Dict[str, Any]] = []
    bottlenecks: List[str] = []
    total_route_km = 0.0
    covered_priority_sum = 0.0
    total_priority_sum = sum(float(z.get("priority_score", 0.0)) for z in zones) or 1.0

    for z in ordered:
        z_lat = z["latitude"]
        z_lon = z["longitude"]
        p_score = float(z.get("priority_score", 0.0))
        people = int(z.get("detected_people", 0))

        dist_km = 0.0
        if start_lat is not None and start_lon is not None:
            dist_km = round(haversine_m(start_lat, start_lon, z_lat, z_lon) / 1000.0, 2)

        need_teams = 2 if p_score >= 80 else 1
        need_amb = 1 if (people > 0 or p_score >= 65) else 0
        need_sup = 1

        alloc_t = min(rem_teams, need_teams)
        alloc_a = min(rem_amb, need_amb)
        alloc_s = min(rem_sup, need_sup)

        if alloc_t > 0 or alloc_a > 0:
            rem_teams -= alloc_t
            rem_amb -= alloc_a
            rem_sup -= alloc_s
            total_route_km += dist_km
            covered_priority_sum += p_score
            is_partial = (alloc_t < need_teams) or (alloc_a < need_amb)
            allocations.append({
                "zone_code": z.get("zone_code"),
                "zone_name": z.get("zone_name"),
                "priority_score": p_score,
                "gap_score": gaps_by_zone.get(z.get("zone_name", ""), {}).get("gap_score", 0.0),
                "teams_assigned": alloc_t,
                "ambulances_assigned": alloc_a,
                "supply_units_assigned": alloc_s,
                "estimated_route_km": dist_km,
                "coverage_status": "Partial" if is_partial else "Full",
            })
            if is_partial:
                bottlenecks.append(f"{z.get('zone_code')}: under-resourced (assigned {alloc_t}/{need_teams} teams, {alloc_a}/{need_amb} ambulances)")
            if "compromised" in str(z.get("accessibility_status", "")).lower():
                bottlenecks.append(f"{z.get('zone_code')}: access hazard may delay ground vehicles")
        else:
            uncovered.append({
                "zone_code": z.get("zone_code"),
                "zone_name": z.get("zone_name"),
                "priority_score": p_score,
                "reason": "Rescue teams and ambulances exhausted in earlier allocations",
            })

    total_available = max(1, rescue_teams + ambulances + supply_units)
    used_total = (rescue_teams - rem_teams) + (ambulances - rem_amb) + (supply_units - rem_sup)
    utilisation_pct = round((used_total / total_available) * 100.0, 1)
    priority_coverage_pct = round((covered_priority_sum / total_priority_sum) * 100.0, 1)

    return {
        "strategy": strategy,
        "strategy_label": strategy_label,
        "zones_covered": len(allocations),
        "uncovered_count": len(uncovered),
        "total_estimated_route_km": round(total_route_km, 2),
        "resource_utilisation_pct": utilisation_pct,
        "priority_weighted_coverage_pct": priority_coverage_pct,
        "allocations": allocations,
        "uncovered_zones": uncovered,
        "bottlenecks": bottlenecks[:6],
    }


def run_what_if_simulation(
    zones: List[Dict[str, Any]],
    gaps: List[Dict[str, Any]],
    rescue_teams: int,
    ambulances: int,
    supply_units: int,
    selected_strategy: str = "priority_first",
    start_lat: Optional[float] = None,
    start_lon: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Compare all three rescue deployment strategies under identical resource constraints.
    Returns RECOMMENDED PLAN, ALTERNATIVE PLAN, UNADDRESSED NEEDS, and comparison metrics.
    """
    gaps_by_zone = {g.get("zone_name", ""): g for g in gaps}
    strategies = ["priority_first", "rescue_gap_first", "accessibility_constrained"]
    results = [
        _simulate_strategy(
            st,
            zones,
            gaps_by_zone,
            rescue_teams,
            ambulances,
            supply_units,
            start_lat,
            start_lon,
        )
        for st in strategies
    ]

    selected = next((r for r in results if r["strategy"] == selected_strategy), results[0])
    # Rank by priority-weighted coverage and zones covered, minus distance penalty
    best = max(
        results,
        key=lambda r: (r["priority_weighted_coverage_pct"], r["zones_covered"], -r["total_estimated_route_km"]),
    )
    alt = next((r for r in results if r["strategy"] != best["strategy"]), results[1])

    explanation = (
        f"Under assumptions ({rescue_teams} rescue teams, {ambulances} ambulances, {supply_units} supply units), "
        f"'{best['strategy_label']}' achieves {best['priority_weighted_coverage_pct']}% priority-weighted coverage "
        f"across {best['zones_covered']} zone(s) with {best['total_estimated_route_km']} km total estimated transit "
        f"and {best['uncovered_count']} uncovered zone(s)."
    )

    return {
        "disclaimer": (
            "PLANNING SIMULATION ONLY: Does not guarantee actual rescue outcomes or reflect real-time team availability."
        ),
        "inputs": {
            "rescue_teams": rescue_teams,
            "ambulances": ambulances,
            "supply_units": supply_units,
            "selected_strategy": selected_strategy,
        },
        "selected_plan": selected,
        "recommended_plan": best,
        "alternative_plan": alt,
        "unaddressed_needs": selected["uncovered_zones"],
        "scenario_comparison": results,
        "explanation": explanation,
    }
