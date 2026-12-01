import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Circle, GeoJSON, MapContainer, Marker, Polyline, Popup, TileLayer } from "react-leaflet";
import L from "leaflet";
import { Layers, RefreshCw, Route } from "lucide-react";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { BASEMAP_OPTIONS, BasemapStyle, MapViewSync, OfflineGridLayer } from "../maps/TacticalMapHelpers";
import { api } from "../services/api";
import type {
  EmergencyFacility,
  PriorityZone,
  RescueGap,
  ResourceAssignment,
  SatelliteAnalysis,
  UAVDetection,
} from "../types/ares";

const makeIcon = (color: string, size = 14) =>
  L.divIcon({
    className: "ares-marker",
    html: `<div style="width:${size}px;height:${size}px;border-radius:9999px;background:${color};border:2px solid #060b14;box-shadow:0 0 8px ${color}"></div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });

const INCIDENT_ICON = makeIcon("#ef4444", 18);
const PERSON_ICON = makeIcon("#f97316", 14);
const VEHICLE_ICON = makeIcon("#3b82f6", 12);
const FACILITY_ICON = makeIcon("#10b981", 15);
const GAP_ICON = makeIcon("#eab308", 16);

export const GeospatialMapPage: React.FC = () => {
  const { activeIncidentId, activeIncident } = useIncidentContext();
  const navigate = useNavigate();

  const [detections, setDetections] = useState<UAVDetection[]>([]);
  const [zones, setZones] = useState<PriorityZone[]>([]);
  const [gaps, setGaps] = useState<RescueGap[]>([]);
  const [facilities, setFacilities] = useState<EmergencyFacility[]>([]);
  const [satellites, setSatellites] = useState<SatelliteAnalysis[]>([]);
  const [assignments, setAssignments] = useState<ResourceAssignment[]>([]);

  const [layers, setLayers] = useState({
    detections: true,
    priorityZones: true,
    rescueGaps: true,
    facilities: true,
    satellitePolygons: true,
    routes: true,
  });

  const [routeResult, setRouteResult] = useState<any>(null);
  const [selectedFacilityId, setSelectedFacilityId] = useState<string>("");
  const [selectedZoneId, setSelectedZoneId] = useState<string>("");
  const [basemap, setBasemap] = useState<BasemapStyle>("osm");
  const [tileErrors, setTileErrors] = useState(0);

  const loadAll = useCallback(async () => {
    if (!activeIncidentId) return;
    const [d, z, g, f, s, a] = await Promise.all([
      api.listDetections(activeIncidentId),
      api.listPriorityZones(activeIncidentId),
      api.listRescueGaps(activeIncidentId),
      api.listFacilities(activeIncidentId),
      api.listSatelliteAnalyses(activeIncidentId),
      api.listAssignments(activeIncidentId),
    ]);
    setDetections(d);
    setZones(z);
    setGaps(g);
    setFacilities(f);
    setSatellites(s);
    setAssignments(a);
    if (f.length > 0) setSelectedFacilityId(f[0].id);
    if (z.length > 0) setSelectedZoneId(z[0].id);
  }, [activeIncidentId]);

  useEffect(() => {
    loadAll().catch(() => {});
  }, [loadAll]);

  const handleComputeRoute = async () => {
    const fac = facilities.find((f) => f.id === selectedFacilityId);
    const zon = zones.find((z) => z.id === selectedZoneId);
    if (!fac || !zon) return;
    const res = await api.computeRoute(fac.latitude, fac.longitude, zon.latitude, zon.longitude);
    setRouteResult(res);
  };

  if (!activeIncidentId || !activeIncident) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to open the Geospatial Command Map."
        action={
          <button
            type="button"
            onClick={() => navigate("/app/activate")}
            className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950"
          >
            Activate Disaster
          </button>
        }
      />
    );
  }

  const center: [number, number] =
    activeIncident.latitude !== null && activeIncident.longitude !== null
      ? [activeIncident.latitude, activeIncident.longitude]
      : [12.57, 78.67];

  const geoDets = detections.filter((d) => d.latitude !== null && d.longitude !== null);
  const activeBasemapObj = BASEMAP_OPTIONS.find((b) => b.id === basemap) || BASEMAP_OPTIONS[0];
  const hasGoogleKey = Boolean(import.meta.env.VITE_GOOGLE_MAPS_API_KEY);

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Geospatial Command Centre Map"
        subtitle="Unified operational map fusing incident origin, georeferenced UAV detections, satellite overlays, priority heatmap, rescue gaps, and routes."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="basemap-select" className="sr-only">Basemap Layer</label>
            <select
              id="basemap-select"
              value={basemap}
              onChange={(e) => {
                setTileErrors(0);
                setBasemap(e.target.value as BasemapStyle);
              }}
              className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-slate-200"
            >
              {BASEMAP_OPTIONS.map((b) => (
                <option key={b.id} value={b.id}>{b.label}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => api.listFacilities(activeIncidentId, true).then(setFacilities)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200 hover:border-cyan-500/50"
            >
              <RefreshCw className="w-3.5 h-3.5 text-cyan-400" />
              Refresh Facilities
            </button>
          </div>
        }
      />

      {!hasGoogleKey && (
        <AlertBanner tone="info" title="OpenStreetMap / Leaflet Map Engine Active (No Google Maps API Key Required)">
          Google Maps JavaScript API key is not configured. ARES AI is running on OpenStreetMap + Leaflet with automatic Offline Tactical Grid fallback if tile servers are unreachable.
          {tileErrors > 3 && " (External map tiles failed to load — Offline Tactical Grid fallback active.)"}
        </AlertBanner>
      )}

      {/* Layer Toggles */}
      <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-3 flex flex-wrap items-center gap-3 text-xs">
        <span className="font-semibold text-slate-300 flex items-center gap-1.5">
          <Layers className="w-4 h-4 text-cyan-400" /> Map Layers:
        </span>
        {[
          { k: "detections", label: `Detections (${geoDets.length})` },
          { k: "priorityZones", label: `Priority Zones (${zones.length})` },
          { k: "rescueGaps", label: `Rescue Gaps (${gaps.length})` },
          { k: "facilities", label: `Facilities (${facilities.length})` },
          { k: "satellitePolygons", label: "Satellite Overlay" },
          { k: "routes", label: "Rescue Routes" },
        ].map((item) => (
          <label key={item.k} className="inline-flex items-center gap-1.5 cursor-pointer bg-slate-950 border border-slate-800 px-2.5 py-1 rounded-lg">
            <input
              type="checkbox"
              checked={(layers as any)[item.k]}
              onChange={(e) => setLayers({ ...layers, [item.k]: e.target.checked })}
              className="accent-cyan-400"
            />
            <span>{item.label}</span>
          </label>
        ))}
      </div>

      {/* Interactive Map */}
      <div className="h-[500px] w-full rounded-xl overflow-hidden border border-slate-800 shadow-2xl relative z-0">
        <MapContainer center={center} zoom={13} style={{ height: "500px", width: "100%" }}>
          <MapViewSync center={center} zoom={13} />
          <OfflineGridLayer />
          {basemap !== "offline_grid" && activeBasemapObj.url && (
            <TileLayer
              key={basemap}
              zIndex={2}
              attribution={activeBasemapObj.attribution}
              url={activeBasemapObj.url}
              eventHandlers={{
                tileerror: () => setTileErrors((c) => c + 1),
              }}
            />
          )}

          {/* Incident Origin */}
          {activeIncident.latitude !== null && activeIncident.longitude !== null && (
            <Marker position={[activeIncident.latitude, activeIncident.longitude]} icon={INCIDENT_ICON}>
              <Popup>
                <div className="text-xs text-slate-900 space-y-1">
                  <strong>{activeIncident.title}</strong>
                  <div>Type: {activeIncident.disaster_type}</div>
                  <div>Source: {activeIncident.geocoding_source}</div>
                </div>
              </Popup>
            </Marker>
          )}

          {/* Satellite GeoJSON Overlays */}
          {layers.satellitePolygons &&
            satellites.map(
              (sat) =>
                sat.geojson_overlay?.features?.length > 0 && (
                  <GeoJSON
                    key={sat.id}
                    data={sat.geojson_overlay as any}
                    style={{ color: "#22d3ee", weight: 2, fillColor: "#06b6d4", fillOpacity: 0.18 }}
                  />
                )
            )}

          {/* Priority Heatmap Circles */}
          {layers.priorityZones &&
            zones.map((z) => {
              const color =
                z.risk_category === "CRITICAL"
                  ? "#ef4444"
                  : z.risk_category === "HIGH"
                  ? "#f97316"
                  : z.risk_category === "MODERATE"
                  ? "#eab308"
                  : "#10b981";
              return (
                <Circle
                  key={z.id}
                  center={[z.latitude, z.longitude]}
                  radius={z.radius_m || 350}
                  pathOptions={{ color, fillColor: color, fillOpacity: 0.28, weight: 2 }}
                >
                  <Popup>
                    <div className="text-xs text-slate-900 space-y-1">
                      <strong>{z.zone_code}: {z.zone_name}</strong>
                      <div>Score: {z.priority_score}/100 ({z.risk_category})</div>
                      <div>Detected People: {z.detected_people}</div>
                      <div>Action: {z.recommended_action}</div>
                    </div>
                  </Popup>
                </Circle>
              );
            })}

          {/* Rescue Gap Markers */}
          {layers.rescueGaps &&
            gaps.map((g) => (
              <Marker key={g.id} position={[g.latitude + 0.0005, g.longitude + 0.0005]} icon={GAP_ICON}>
                <Popup>
                  <div className="text-xs text-slate-900 space-y-1">
                    <strong>RESCUE GAP: {g.gap_category}</strong>
                    <div>Score: {g.gap_score}/100</div>
                    <div>{g.rationale}</div>
                    <div className="italic">{g.availability_disclaimer}</div>
                  </div>
                </Popup>
              </Marker>
            ))}

          {/* UAV Detections */}
          {layers.detections &&
            geoDets.map((d) => (
              <Marker
                key={d.id}
                position={[d.latitude!, d.longitude!]}
                icon={d.object_class.toLowerCase() === "person" ? PERSON_ICON : VEHICLE_ICON}
              >
                <Popup>
                  <div className="text-xs text-slate-900 space-y-1">
                    <strong>{d.object_class.toUpperCase()} ({(d.confidence * 100).toFixed(0)}%)</strong>
                    <div>Source: {d.source_file}</div>
                    <div>Quality: {d.location_quality}</div>
                  </div>
                </Popup>
              </Marker>
            ))}

          {/* Emergency Facilities */}
          {layers.facilities &&
            facilities.map((f) => (
              <Marker key={f.id} position={[f.latitude, f.longitude]} icon={FACILITY_ICON}>
                <Popup>
                  <div className="text-xs text-slate-900 space-y-1">
                    <strong>{f.name}</strong>
                    <div>Type: {f.facility_type} ({f.distance_km ?? "?"} km)</div>
                    <div>{f.availability_note}</div>
                  </div>
                </Popup>
              </Marker>
            ))}

          {/* Assignment Routes + Custom Route Preview */}
          {layers.routes &&
            assignments.map((a) => {
              const coords = a.route_geojson?.coordinates;
              if (!Array.isArray(coords) || coords.length < 2) return null;
              const latlngs = coords.map((c: number[]) => [c[1], c[0]] as [number, number]);
              return <Polyline key={a.id} positions={latlngs} pathOptions={{ color: "#38bdf8", weight: 3, dashArray: "6 4" }} />;
            })}

          {layers.routes && routeResult?.geometry?.coordinates?.length > 1 && (
            <Polyline
              positions={routeResult.geometry.coordinates.map((c: number[]) => [c[1], c[0]] as [number, number])}
              pathOptions={{ color: "#22c55e", weight: 4 }}
            />
          )}
        </MapContainer>
      </div>

      {/* Interactive Rescue Route Planner */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3">
        <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
          <Route className="w-4 h-4 text-cyan-400" />
          Suggested Rescue Route Calculator (Google Routes / OSRM Fallback)
        </h2>
        <div className="grid sm:grid-cols-3 gap-3 items-end">
          <div>
            <label htmlFor="route-origin" className="block text-xs text-slate-400 mb-1">Origin Facility</label>
            <select
              id="route-origin"
              value={selectedFacilityId}
              onChange={(e) => setSelectedFacilityId(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100"
            >
              {facilities.map((f) => (
                <option key={f.id} value={f.id}>{f.name} ({f.facility_type})</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="route-dest" className="block text-xs text-slate-400 mb-1">Target Priority Zone</label>
            <select
              id="route-dest"
              value={selectedZoneId}
              onChange={(e) => setSelectedZoneId(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100"
            >
              {zones.map((z) => (
                <option key={z.id} value={z.id}>{z.zone_code} — {z.priority_score}/100</option>
              ))}
            </select>
          </div>
          <button
            type="button"
            disabled={!selectedFacilityId || !selectedZoneId}
            onClick={handleComputeRoute}
            className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950 disabled:opacity-40"
          >
            Calculate Rescue Route
          </button>
        </div>

        {routeResult && (
          <AlertBanner tone="warning" title={`Route: ${routeResult.distance_km} km • ~${routeResult.duration_min} min (${routeResult.source})`}>
            {routeResult.safety_note}
          </AlertBanner>
        )}
      </section>
    </div>
  );
};
