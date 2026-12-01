import type {
  AgentExecution,
  DamageAssessment,
  EmergencyFacility,
  EvidenceFile,
  Incident,
  IntegrationStatus,
  LedgerEntry,
  MissionReport,
  PriorityZone,
  RescueGap,
  ResourceAssignment,
  ResourceItem,
  SatelliteAnalysis,
  UAVDetection,
} from "../types/ares";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export function mediaUrl(path: string | null | undefined): string {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE}/api/media?path=${encodeURIComponent(path)}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      msg = errBody.detail || errBody.message || msg;
    } catch {
      // ignore non-json error body
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Overview & Analytics
  getOverview: (includeDemo = true) =>
    request<{
      total_active_incidents: number;
      critical_priority_zones: number;
      detected_people: number;
      damaged_infrastructure: number;
      evidence_processed: number;
      available_facilities: number;
      pending_agent_tasks: number;
      latest_updates: Array<{
        id: string;
        title: string;
        disaster_type: string;
        location_name: string;
        activation_stage: string;
        is_demo: boolean;
        updated_at: string;
      }>;
    }>(`/api/analytics/overview?include_demo=${includeDemo}`),

  getIncidentAnalytics: (incidentId: string) =>
    request<Record<string, any>>(`/api/analytics/incident/${incidentId}`),

  // Incidents
  listIncidents: (includeDemo = true) =>
    request<Incident[]>(`/api/incidents?include_demo=${includeDemo}`),

  createIncident: (body: {
    location_name: string;
    disaster_type: string;
    latitude?: number | null;
    longitude?: number | null;
    title?: string;
  }) =>
    request<Incident>("/api/incidents", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  getIncident: (id: string) => request<Incident>(`/api/incidents/${id}`),

  deleteIncident: (id: string) =>
    request<{ deleted: boolean }>(`/api/incidents/${id}`, { method: "DELETE" }),

  // Evidence
  uploadEvidence: (formData: FormData) =>
    request<EvidenceFile[]>("/api/evidence/upload", {
      method: "POST",
      body: formData,
    }),

  listEvidence: (incidentId: string) =>
    request<EvidenceFile[]>(`/api/evidence/${incidentId}`),

  setEvidenceCoverage: (evidenceId: string, centerLat: number, centerLon: number, polygon: Record<string, any>) =>
    request<EvidenceFile>(`/api/evidence/item/${evidenceId}/coverage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        coverage_polygon_json: polygon,
        center_lat: centerLat,
        center_lon: centerLon,
      }),
    }),

  processVideo: (evidenceId: string) =>
    request<{ queued: boolean }>(`/api/evidence/item/${evidenceId}/process-video`, {
      method: "POST",
    }),

  // Satellite & Multi-Temporal
  runSatelliteAnalysis: (body: {
    incident_id: string;
    pre_acquisition_date?: string;
    post_acquisition_date?: string;
    dataset?: string;
    aoi_radius_km?: number;
  }) =>
    request<SatelliteAnalysis>("/api/satellite/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  compareSatelliteUpload: (formData: FormData) =>
    request<SatelliteAnalysis>("/api/satellite/compare-upload", {
      method: "POST",
      body: formData,
    }),

  listSatelliteAnalyses: (incidentId: string) =>
    request<SatelliteAnalysis[]>(`/api/satellite/${incidentId}`),

  // Analysis, Detections, Damage
  startAnalysis: (incidentId: string) =>
    request<{ incident_id: string; status: string; agents: any[] }>("/api/analysis/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ incident_id: incidentId }),
    }),

  listDetections: (incidentId: string, objectClass = "all") =>
    request<UAVDetection[]>(
      `/api/detections?incident_id=${encodeURIComponent(incidentId)}&object_class=${encodeURIComponent(objectClass)}`
    ),

  listDamage: (incidentId: string) =>
    request<DamageAssessment[]>(`/api/damage/${incidentId}`),

  reviewDamage: (damageId: string, severity: string, notes: string) =>
    request<DamageAssessment>(`/api/damage/${damageId}/review`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ severity, human_verified: true, human_reviewer_notes: notes }),
    }),

  // Agents & Ledger
  listAgents: (incidentId: string) =>
    request<AgentExecution[]>(`/api/agents/status?incident_id=${encodeURIComponent(incidentId)}`),

  listLedger: (incidentId: string) =>
    request<LedgerEntry[]>(`/api/ledger/${incidentId}`),

  // Priority Radar & Rescue Gaps
  listPriorityZones: (incidentId: string) =>
    request<PriorityZone[]>(`/api/priority-zones?incident_id=${encodeURIComponent(incidentId)}`),

  recalculatePriority: (incidentId: string, weights: Record<string, number>) =>
    request<PriorityZone[]>("/api/priority-zones/recalculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ incident_id: incidentId, weights }),
    }),

  explainPriorityZone: (zoneId: string) =>
    request<{ zone_id: string; mode: string; explanation: string }>(
      `/api/priority-zones/${zoneId}/explain`,
      { method: "POST" }
    ),

  listRescueGaps: (incidentId: string) =>
    request<RescueGap[]>(`/api/rescue-gaps?incident_id=${encodeURIComponent(incidentId)}`),

  // Geospatial & Georeferencing
  searchLocations: (query: string) =>
    request<Array<{ label: string; latitude: number; longitude: number; source: string }>>(
      `/api/geospatial/search?q=${encodeURIComponent(query)}`
    ),

  listFacilities: (incidentId: string, refresh = false) =>
    request<EmergencyFacility[]>(
      `/api/geospatial/facilities?incident_id=${encodeURIComponent(incidentId)}&refresh=${refresh}`
    ),

  computeRoute: (originLat: number, originLon: number, destLat: number, destLon: number) =>
    request<Record<string, any>>("/api/geospatial/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        origin_lat: originLat,
        origin_lon: originLon,
        dest_lat: destLat,
        dest_lon: destLon,
      }),
    }),

  projectGeoref: (body: Record<string, any>) =>
    request<Record<string, any>>("/api/geospatial/project", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  evaluateAccuracy: (samples: Array<{ est_lat: number; est_lon: number; gt_lat: number; gt_lon: number }>) =>
    request<Record<string, any>>("/api/geospatial/evaluate-accuracy", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ samples }),
    }),

  // Simulator
  runSimulator: (body: {
    incident_id: string;
    rescue_teams: number;
    ambulances: number;
    supply_units: number;
    strategy: string;
    start_lat?: number;
    start_lon?: number;
  }) =>
    request<Record<string, any>>("/api/simulator/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  // Resources
  listResources: (incidentId: string) =>
    request<ResourceItem[]>(`/api/resources?incident_id=${encodeURIComponent(incidentId)}`),

  createResource: (body: Record<string, any>) =>
    request<ResourceItem>("/api/resources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  assignResource: (body: Record<string, any>) =>
    request<ResourceAssignment>("/api/resources/assign", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  listAssignments: (incidentId: string) =>
    request<ResourceAssignment[]>(`/api/resources/assignments?incident_id=${encodeURIComponent(incidentId)}`),

  updateAssignment: (assignmentId: string, status: string) =>
    request<ResourceAssignment>(`/api/resources/assignments/${assignmentId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),

  // Reports
  generateReport: (incidentId: string) =>
    request<MissionReport>("/api/reports/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ incident_id: incidentId }),
    }),

  listReports: (incidentId: string) =>
    request<MissionReport[]>(`/api/reports/${incidentId}`),

  downloadReportUrl: (reportId: string, format: "pdf" | "csv" | "geojson") =>
    `${API_BASE}/api/reports/${reportId}/download?format=${format}`,

  // Integrations
  getIntegrations: () => request<IntegrationStatus[]>("/api/integrations/status"),
  testIntegrations: () =>
    request<IntegrationStatus[]>("/api/integrations/test", { method: "POST" }),

  // Demo
  launchDemo: () => request<{ incident_id: string; title: string }>("/api/demo/launch", { method: "POST" }),
  resetDemo: () => request<{ reset: boolean }>("/api/demo/reset", { method: "POST" }),

  // Commander Chat
  askCommander: (incidentId: string, question: string) =>
    request<{ answer: string; mode: string }>("/api/commander/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ incident_id: incidentId, question }),
    }),
};
