import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { MapContainer, Marker, Popup, TileLayer, useMapEvents } from "react-leaflet";
import L from "leaflet";
import {
  CheckCircle2,
  Compass,
  Flame,
  Layers,
  MapPin,
  Mountain,
  Navigation,
  Rocket,
  Search,
  Waves,
  Wind,
} from "lucide-react";
import { AlertBanner, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { BASEMAP_OPTIONS, BasemapStyle, MapViewSync, OfflineGridLayer } from "../maps/TacticalMapHelpers";
import { api } from "../services/api";
import type { EmergencyFacility } from "../types/ares";

const pinIcon = L.divIcon({
  className: "ares-pin",
  html: `<div style="width:18px;height:18px;border-radius:9999px;background:#ef4444;border:3px solid #22d3ee;box-shadow:0 0 12px rgba(239,68,68,0.8)"></div>`,
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

const facilityIcon = L.divIcon({
  className: "ares-facility-pin",
  html: `<div style="width:13px;height:13px;border-radius:9999px;background:#10b981;border:2px solid #060b14;box-shadow:0 0 8px #10b981"></div>`,
  iconSize: [13, 13],
  iconAnchor: [6, 6],
});

const DISASTER_OPTIONS = [
  { id: "flood", label: "Flood", icon: Waves },
  { id: "earthquake", label: "Earthquake", icon: Layers },
  { id: "cyclone", label: "Cyclone", icon: Wind },
  { id: "landslide", label: "Landslide", icon: Mountain },
  { id: "fire", label: "Fire", icon: Flame },
  { id: "infrastructure_collapse", label: "Infrastructure Collapse", icon: Compass },
  { id: "other", label: "Other", icon: MapPin },
];

const STAGE_ORDER = [
  "INCIDENT REGISTERED",
  "GEOGRAPHIC ANALYSIS",
  "SATELLITE DATA SEARCH",
  "EVIDENCE PROCESSING",
  "AI ASSESSMENT",
  "RISK PRIORITISATION",
  "RESCUE PLANNING",
];

const FOCUS_CITIES = [
  { name: "Chennai", label: "Chennai, Tamil Nadu, India", lat: 13.0827, lon: 80.2707, note: "Coastal Flood / Cyclone Focus" },
  { name: "Bangalore", label: "Bengaluru (Bangalore), Karnataka, India", lat: 12.9716, lon: 77.5946, note: "Urban Flood / Infrastructure Focus" },
  { name: "Salem", label: "Salem, Tamil Nadu, India", lat: 11.6643, lon: 78.1460, note: "Basin / Landslide Focus" },
];

const PinSelector: React.FC<{ onSelect: (lat: number, lon: number) => void }> = ({ onSelect }) => {
  useMapEvents({
    click(e) {
      onSelect(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
    },
  });
  return null;
};

export const ActivateDisasterPage: React.FC = () => {
  const { refreshIncidents, activeIncident, announce } = useIncidentContext();
  const navigate = useNavigate();

  const [locationName, setLocationName] = useState("");
  const [disasterType, setDisasterType] = useState("flood");
  const [pinCoords, setPinCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [suggestions, setSuggestions] = useState<Array<{ label: string; latitude: number; longitude: number; source: string }>>([]);
  const [searching, setSearching] = useState(false);
  const [basemap, setBasemap] = useState<BasemapStyle>("osm");
  const [facilities, setFacilities] = useState<EmergencyFacility[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdIncidentId, setCreatedIncidentId] = useState<string | null>(null);

  // Debounced autocomplete search when typing location
  useEffect(() => {
    const q = locationName.trim();
    if (q.length < 3 || q.startsWith("Pinned Coordinates") || q.startsWith("Device Location")) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await api.searchLocations(q);
        setSuggestions(res);
      } catch {
        setSuggestions([]);
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [locationName]);

  const handleLocateOnMap = async () => {
    const q = locationName.trim();
    if (q.length < 2) return;
    setSearching(true);
    setError(null);
    try {
      const res = await api.searchLocations(q);
      setSuggestions(res);
      if (res.length > 0) {
        setPinCoords({ lat: res[0].latitude, lon: res[0].longitude });
      } else {
        setError("Could not find coordinates for that query. Click anywhere on the map to drop a pin manually.");
      }
    } catch {
      setError("Location search service unreachable. Click on the map to pin coordinates manually.");
    } finally {
      setSearching(false);
    }
  };

  const handleUseDeviceLocation = () => {
    if (!navigator.geolocation) {
      setError("Device geolocation is not supported by this browser.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lon = Number(pos.coords.longitude.toFixed(6));
        setPinCoords({ lat, lon });
        setSuggestions([]);
        if (!locationName.trim() || locationName.startsWith("Pinned Coordinates")) {
          setLocationName(`Device Location (${lat}, ${lon})`);
        }
        setError(null);
      },
      (err) => {
        setError(`Location permission unavailable: ${err.message}`);
      }
    );
  };

  const handleActivate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!locationName.trim()) {
      setError("Please enter a disaster location or select a pin on the map.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setSuggestions([]);
    try {
      const inc = await api.createIncident({
        location_name: locationName.trim(),
        disaster_type: disasterType,
        latitude: pinCoords?.lat ?? null,
        longitude: pinCoords?.lon ?? null,
      });
      await refreshIncidents(inc.id);
      setCreatedIncidentId(inc.id);
      if (inc.latitude !== null && inc.longitude !== null) {
        setPinCoords({ lat: inc.latitude, lon: inc.longitude });
        const facs = await api.listFacilities(inc.id).catch(() => []);
        setFacilities(facs);
      }
      announce(`Incident ${inc.id} activated for ${inc.location_name}`);
    } catch (err: any) {
      setError(err.message || "Failed to activate incident");
    } finally {
      setSubmitting(false);
    }
  };

  const activeBasemapObj = BASEMAP_OPTIONS.find((b) => b.id === basemap) || BASEMAP_OPTIONS[0];
  const mapCenter: [number, number] = pinCoords ? [pinCoords.lat, pinCoords.lon] : [12.57, 78.67];
  const mapZoom = pinCoords ? 12 : 7;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="One-Minute Disaster Activation"
        subtitle="Only two questions required. Coordinates, weather, and nearby emergency facilities resolve automatically."
      />

      {error && (
        <AlertBanner tone="critical" title="Activation Validation">
          {error}
        </AlertBanner>
      )}

      <form onSubmit={handleActivate} className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-6">
          {/* Question 1 */}
          <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-cyan-300">
                1. WHERE DID THE DISASTER HAPPEN?
              </h2>
              <StatusBadge label="Mandatory" tone="info" />
            </div>

            <div className="relative">
              <div className="flex flex-wrap items-center gap-2 mb-2.5">
                <span className="text-[11px] font-mono uppercase text-slate-400">Focus Corridor:</span>
                {FOCUS_CITIES.map((city) => (
                  <button
                    key={city.name}
                    type="button"
                    onClick={() => {
                      setLocationName(city.label);
                      setPinCoords({ lat: city.lat, lon: city.lon });
                      setSuggestions([]);
                      setError(null);
                    }}
                    className={`rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                      pinCoords && Math.abs(pinCoords.lat - city.lat) < 0.05 && Math.abs(pinCoords.lon - city.lon) < 0.05
                        ? "bg-cyan-500/20 border-cyan-400 text-cyan-200"
                        : "bg-slate-900 border-slate-700 text-slate-200 hover:border-cyan-500/50"
                    }`}
                  >
                    {city.name}
                  </button>
                ))}
              </div>
              <label htmlFor="disaster-location" className="block text-xs font-medium text-slate-300 mb-1.5">
                Location Name, City, Address, or Landmark (Chennai, Bangalore, Salem)
              </label>
              <div className="flex flex-wrap gap-2">
                <input
                  id="disaster-location"
                  type="text"
                  required
                  value={locationName}
                  onChange={(e) => setLocationName(e.target.value)}
                  placeholder="e.g. Chennai, Bangalore, or Salem"
                  className="flex-1 min-w-[200px] rounded-lg bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500"
                />
                <button
                  type="button"
                  disabled={searching || locationName.trim().length < 2}
                  onClick={handleLocateOnMap}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-40"
                >
                  <Search className="w-3.5 h-3.5" aria-hidden="true" />
                  {searching ? "Locating..." : "Locate on Map"}
                </button>
                <button
                  type="button"
                  onClick={handleUseDeviceLocation}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/50"
                >
                  <Navigation className="w-3.5 h-3.5 text-cyan-400" aria-hidden="true" />
                  Use Device GPS
                </button>
              </div>

              {/* Autocomplete Dropdown */}
              {suggestions.length > 0 && (
                <ul
                  role="listbox"
                  aria-label="Location suggestions"
                  className="mt-1.5 rounded-lg bg-slate-950 border border-slate-700 divide-y divide-slate-800 max-h-44 overflow-y-auto"
                >
                  {suggestions.map((s, idx) => (
                    <li key={idx}>
                      <button
                        type="button"
                        onClick={() => {
                          setLocationName(s.label);
                          setPinCoords({ lat: s.latitude, lon: s.longitude });
                          setSuggestions([]);
                        }}
                        className="w-full text-left px-3 py-2 text-xs text-slate-200 hover:bg-slate-800 flex items-center justify-between gap-2"
                      >
                        <span className="truncate">{s.label}</span>
                        <span className="font-mono text-[10px] text-cyan-300 shrink-0">
                          {s.latitude.toFixed(3)}, {s.longitude.toFixed(3)}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}

              {pinCoords && (
                <p className="text-xs text-emerald-300 mt-2 font-mono">
                  Selected Pin: {pinCoords.lat}, {pinCoords.lon}
                  {facilities.length > 0 && ` • ${facilities.length} nearby emergency facilities mapped`}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-slate-400">
                  Click anywhere on the map to pin exact coordinates (works offline &amp; without API keys).
                </p>
                <select
                  aria-label="Activation Map Basemap"
                  value={basemap}
                  onChange={(e) => setBasemap(e.target.value as BasemapStyle)}
                  className="rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1 text-[11px] text-slate-200"
                >
                  {BASEMAP_OPTIONS.map((b) => (
                    <option key={b.id} value={b.id}>{b.label}</option>
                  ))}
                </select>
              </div>
              <div className="h-64 w-full rounded-xl overflow-hidden border border-slate-800 relative z-0">
                <MapContainer
                  center={mapCenter}
                  zoom={mapZoom}
                  style={{ height: "256px", width: "100%" }}
                >
                  <OfflineGridLayer />
                  <MapViewSync center={mapCenter} zoom={mapZoom} />
                  {basemap !== "offline_grid" && activeBasemapObj.url && (
                    <TileLayer
                      key={basemap}
                      zIndex={2}
                      attribution={activeBasemapObj.attribution}
                      url={activeBasemapObj.url}
                    />
                  )}
                  <PinSelector
                    onSelect={(lat, lon) => {
                      setPinCoords({ lat, lon });
                      if (!locationName.trim() || locationName.startsWith("Pinned Coordinates")) {
                        setLocationName(`Pinned Coordinates (${lat}, ${lon})`);
                      }
                    }}
                  />
                  {!pinCoords &&
                    FOCUS_CITIES.map((city) => (
                      <Marker
                        key={city.name}
                        position={[city.lat, city.lon]}
                        icon={facilityIcon}
                        eventHandlers={{
                          click: () => {
                            setLocationName(city.label);
                            setPinCoords({ lat: city.lat, lon: city.lon });
                          },
                        }}
                      >
                        <Popup>
                          <div className="text-xs text-slate-900">
                            <strong>{city.name} Focus Sector</strong>
                            <div>{city.note}</div>
                            <div className="text-cyan-700 font-semibold">Pin selected on click</div>
                          </div>
                        </Popup>
                      </Marker>
                    ))}
                  {pinCoords && (
                    <Marker position={[pinCoords.lat, pinCoords.lon]} icon={pinIcon}>
                      <Popup>
                        <div className="text-xs text-slate-900">
                          <strong>Selected Disaster Location</strong>
                          <div>{pinCoords.lat}, {pinCoords.lon}</div>
                        </div>
                      </Popup>
                    </Marker>
                  )}
                  {facilities.map((f) => (
                    <Marker key={f.id} position={[f.latitude, f.longitude]} icon={facilityIcon}>
                      <Popup>
                        <div className="text-xs text-slate-900">
                          <strong>{f.name}</strong>
                          <div>{f.facility_type} ({f.distance_km ?? "?"} km)</div>
                        </div>
                      </Popup>
                    </Marker>
                  ))}
                </MapContainer>
              </div>
            </div>
          </section>

          {/* Question 2 */}
          <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-cyan-300">2. WHAT HAPPENED?</h2>
              <StatusBadge label="Mandatory" tone="info" />
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5" role="radiogroup" aria-label="Disaster Type">
              {DISASTER_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                const active = disasterType === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    onClick={() => setDisasterType(opt.id)}
                    className={`flex items-center gap-2.5 rounded-xl border px-3.5 py-3 text-left text-xs font-semibold transition-all ${
                      active
                        ? "bg-cyan-500/20 border-cyan-400 text-cyan-200 shadow-lg shadow-cyan-500/10"
                        : "bg-slate-950/70 border-slate-800 text-slate-300 hover:border-slate-700"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{opt.label}</span>
                  </button>
                );
              })}
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-red-500 via-amber-500 to-cyan-500 px-6 py-3.5 text-sm font-extrabold text-slate-950 shadow-xl hover:brightness-110 disabled:opacity-50"
            >
              <Rocket className="w-4 h-4" aria-hidden="true" />
              {submitting ? "ACTIVATING AI RESPONSE..." : "ACTIVATE AI RESPONSE"}
            </button>
          </section>
        </div>

        {/* Incident Activation Timeline */}
        <aside className="lg:col-span-5 space-y-4">
          <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
            <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
              Incident Activation Timeline
            </h2>

            <ol className="space-y-3">
              {STAGE_ORDER.map((stage, idx) => {
                const rec = activeIncident?.timeline_json?.find((t) => t.stage === stage);
                const done = rec?.status === "completed";
                return (
                  <li
                    key={stage}
                    className={`flex items-start gap-3 rounded-lg border p-3 text-xs ${
                      done
                        ? "bg-emerald-950/30 border-emerald-500/35 text-emerald-200"
                        : "bg-slate-950/60 border-slate-800 text-slate-400"
                    }`}
                  >
                    <CheckCircle2
                      className={`w-4 h-4 shrink-0 mt-0.5 ${done ? "text-emerald-400" : "text-slate-600"}`}
                      aria-hidden="true"
                    />
                    <div>
                      <div className="font-mono font-semibold">
                        0{idx + 1}. {stage}
                      </div>
                      {rec?.detail && <div className="text-[11px] opacity-85 mt-0.5">{rec.detail}</div>}
                    </div>
                  </li>
                );
              })}
            </ol>

            {createdIncidentId && (
              <div className="pt-2 space-y-2">
                <AlertBanner tone="verified" title={`Incident ${createdIncidentId} Registered`}>
                  Workspace initialized. Proceed directly to Evidence Upload or Geospatial Command Map.
                </AlertBanner>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => navigate("/app/evidence")}
                    className="flex-1 rounded-lg bg-cyan-500 px-3 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-400"
                  >
                    Upload UAV Evidence →
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/app/map")}
                    className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
                  >
                    Open Command Map →
                  </button>
                </div>
              </div>
            )}
          </div>
        </aside>
      </form>
    </div>
  );
};
