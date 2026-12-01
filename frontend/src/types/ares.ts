export interface TimelineStage {
  stage: string;
  status: string;
  timestamp?: string;
  detail?: string;
}

export interface Incident {
  id: string;
  title: string;
  disaster_type: string;
  location_name: string;
  latitude: number | null;
  longitude: number | null;
  geocoding_source: string;
  status: string;
  activation_stage: string;
  timeline_json: TimelineStage[];
  weather_json: Record<string, any>;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface EvidenceFile {
  id: string;
  incident_id: string;
  filename: string;
  original_filename: string;
  file_path: string;
  annotated_path: string | null;
  file_type: string;
  category: string;
  source: string;
  file_size_bytes: number;
  processing_status: string;
  metadata_status: string;
  exif_json: Record<string, any>;
  width: number | null;
  height: number | null;
  duration_sec: number | null;
  fps: number | null;
  gps_lat: number | null;
  gps_lon: number | null;
  altitude_m: number | null;
  camera_make: string | null;
  camera_model: string | null;
  capture_timestamp: string | null;
  coverage_polygon_json: Record<string, any> | null;
  detection_timeline_json: Array<{
    frame_number: number;
    timestamp_sec: number;
    total_objects: number;
    counts: Record<string, number>;
  }>;
  processing_progress: number;
  error_message: string | null;
  is_demo: boolean;
  uploaded_at: string;
}

export interface SatelliteAnalysis {
  id: string;
  incident_id: string;
  dataset: string;
  pre_acquisition_date: string;
  post_acquisition_date: string;
  is_historical: boolean;
  index_method: string;
  affected_area_sqkm: number;
  change_percentage: number;
  mean_index_delta: number;
  alignment_status: string;
  pre_image_path: string | null;
  post_image_path: string | null;
  diff_heatmap_path: string | null;
  flood_overlay_path: string | null;
  geojson_overlay: Record<string, any>;
  uncertainty_note: string;
  status: string;
  is_demo: boolean;
  created_at: string;
}

export interface UAVDetection {
  id: string;
  incident_id: string;
  evidence_id: string;
  object_class: string;
  confidence: number;
  bbox_x1: number;
  bbox_y1: number;
  bbox_x2: number;
  bbox_y2: number;
  frame_number: number;
  timestamp_sec: number;
  latitude: number | null;
  longitude: number | null;
  georef_method: string;
  location_quality: string;
  source_file: string;
  priority_level: string;
  model_name: string;
  is_demo: boolean;
  created_at: string;
}

export interface DamageAssessment {
  id: string;
  incident_id: string;
  evidence_id: string | null;
  target_label: string;
  severity: string;
  confidence: number;
  model_used: string;
  is_preliminary: boolean;
  requires_human_review: boolean;
  human_verified: boolean;
  human_reviewer_notes: string | null;
  latitude: number | null;
  longitude: number | null;
  region_json: Record<string, any>;
  provenance: string;
  is_demo: boolean;
  created_at: string;
}

export interface AgentExecution {
  id: string;
  incident_id: string;
  agent_name: string;
  agent_role: string;
  step_order: number;
  status: string;
  processing_time_ms: number;
  input_summary: Record<string, any>;
  output_json: Record<string, any>;
  logs_json: string[];
  confidence: number;
  limitations: string;
  error_message: string | null;
  evidence_refs_json: string[];
  is_demo: boolean;
  created_at: string;
}

export interface FactorContribution {
  raw_score: number | null;
  configured_weight: number;
  effective_weight: number;
  contribution: number;
  status: string;
}

export interface PriorityZone {
  id: string;
  incident_id: string;
  zone_code: string;
  zone_name: string;
  latitude: number;
  longitude: number;
  radius_m: number;
  priority_score: number;
  risk_category: "CRITICAL" | "HIGH" | "MODERATE" | "LOW";
  weights_json: Record<string, number>;
  factors_json: Record<string, FactorContribution>;
  missing_factors_json: string[];
  detected_people: number;
  damage_observations: number;
  accessibility_status: string;
  recommended_action: string;
  confidence_score: number;
  explanation_text: string | null;
  supporting_evidence_json: string[];
  is_demo: boolean;
}

export interface RescueGap {
  id: string;
  incident_id: string;
  zone_id: string | null;
  zone_name: string;
  latitude: number;
  longitude: number;
  gap_score: number;
  gap_category: string;
  nearest_facility_name: string | null;
  nearest_facility_km: number | null;
  road_access_status: string;
  flags_json: string[];
  rationale: string;
  availability_disclaimer: string;
  is_demo: boolean;
}

export interface EmergencyFacility {
  id: string;
  name: string;
  facility_type: string;
  latitude: number;
  longitude: number;
  address: string;
  distance_km: number | null;
  travel_time_min: number | null;
  source: string;
  availability_note: string;
  is_demo: boolean;
}

export interface ResourceItem {
  id: string;
  incident_id: string;
  name: string;
  category: string;
  quantity: number;
  available_quantity: number;
  unit: string;
  base_location: string;
  latitude: number | null;
  longitude: number | null;
  status: string;
  is_demo: boolean;
}

export interface ResourceAssignment {
  id: string;
  incident_id: string;
  resource_id: string;
  zone_id: string | null;
  zone_name: string;
  quantity_assigned: number;
  status: string;
  route_distance_km: number | null;
  route_duration_min: number | null;
  route_geojson: Record<string, any>;
  route_source: string;
  route_safety_note: string;
  rationale: string;
  approved_by: string | null;
  is_demo: boolean;
}

export interface LedgerEntry {
  id: string;
  observation: string;
  source: string;
  method: string;
  model_confidence: number | null;
  location_quality: string;
  acquisition_or_timestamp: string | null;
  classification: string;
  verification_status: string;
  reference_id: string | null;
  is_demo: boolean;
  created_at: string;
}

export interface MissionReport {
  id: string;
  incident_id: string;
  title: string;
  summary_json: Record<string, any>;
  is_demo: boolean;
  created_at: string;
}

export interface IntegrationStatus {
  integration_key: string;
  display_name: string;
  configured: boolean;
  connected: boolean;
  status_message: string;
  last_checked_at?: string;
}
