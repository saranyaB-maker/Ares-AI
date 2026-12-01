from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ---------- Incident ----------
class IncidentCreateRequest(BaseModel):
    location_name: str = Field(..., min_length=1, max_length=300)
    disaster_type: str = Field(..., pattern="^(flood|earthquake|cyclone|landslide|fire|infrastructure_collapse|other)$")
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    title: Optional[str] = Field(None, max_length=200)


class IncidentOut(BaseModel):
    id: str
    title: str
    disaster_type: str
    location_name: str
    latitude: Optional[float]
    longitude: Optional[float]
    geocoding_source: str
    status: str
    activation_stage: str
    timeline_json: List[Dict[str, Any]]
    weather_json: Dict[str, Any]
    is_demo: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------- Evidence ----------
class CoverageAreaUpdate(BaseModel):
    coverage_polygon_json: Dict[str, Any]
    center_lat: Optional[float] = None
    center_lon: Optional[float] = None


class EvidenceOut(BaseModel):
    id: str
    incident_id: str
    filename: str
    original_filename: str
    file_path: str
    annotated_path: Optional[str]
    file_type: str
    category: str
    source: str
    file_size_bytes: int
    processing_status: str
    metadata_status: str
    exif_json: Dict[str, Any]
    width: Optional[int]
    height: Optional[int]
    duration_sec: Optional[float]
    fps: Optional[float]
    gps_lat: Optional[float]
    gps_lon: Optional[float]
    altitude_m: Optional[float]
    camera_make: Optional[str]
    camera_model: Optional[str]
    capture_timestamp: Optional[str]
    coverage_polygon_json: Optional[Dict[str, Any]]
    detection_timeline_json: List[Dict[str, Any]]
    processing_progress: int
    error_message: Optional[str]
    is_demo: bool
    uploaded_at: datetime

    model_config = {"from_attributes": True}


# ---------- Satellite & Temporal Change ----------
class SatelliteRunRequest(BaseModel):
    incident_id: str
    pre_acquisition_date: Optional[str] = None
    post_acquisition_date: Optional[str] = None
    dataset: str = "Sentinel-2 L2A"
    aoi_radius_km: float = Field(default=3.0, ge=0.5, le=25.0)


class SatelliteAnalysisOut(BaseModel):
    id: str
    incident_id: str
    dataset: str
    pre_acquisition_date: str
    post_acquisition_date: str
    is_historical: bool
    index_method: str
    affected_area_sqkm: float
    change_percentage: float
    mean_index_delta: float
    alignment_status: str
    pre_image_path: Optional[str]
    post_image_path: Optional[str]
    diff_heatmap_path: Optional[str]
    flood_overlay_path: Optional[str]
    geojson_overlay: Dict[str, Any]
    uncertainty_note: str
    status: str
    is_demo: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Detections & Georeferencing ----------
class DetectionOut(BaseModel):
    id: str
    incident_id: str
    evidence_id: str
    object_class: str
    confidence: float
    bbox_x1: float
    bbox_y1: float
    bbox_x2: float
    bbox_y2: float
    frame_number: int
    timestamp_sec: float
    latitude: Optional[float]
    longitude: Optional[float]
    georef_method: str
    location_quality: str
    source_file: str
    priority_level: str
    model_name: str
    is_demo: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class GeorefEvaluateRequest(BaseModel):
    uav_lat: float = Field(..., ge=-90, le=90)
    uav_lon: float = Field(..., ge=-180, le=180)
    altitude_m: float = Field(..., gt=0, le=5000)
    pitch_deg: float = Field(default=-90.0, ge=-90, le=0)
    roll_deg: float = Field(default=0.0, ge=-45, le=45)
    yaw_deg: float = Field(default=0.0, ge=0, le=360)
    focal_length_mm: float = Field(default=24.0, gt=1, le=300)
    sensor_width_mm: float = Field(default=36.0, gt=1, le=100)
    image_width: int = Field(default=1920, gt=0)
    image_height: int = Field(default=1080, gt=0)
    bbox_cx: float = Field(default=960.0, ge=0)
    bbox_cy: float = Field(default=540.0, ge=0)
    ground_truth_lat: Optional[float] = Field(None, ge=-90, le=90)
    ground_truth_lon: Optional[float] = Field(None, ge=-180, le=180)


# ---------- Damage Assessment ----------
class DamageReviewRequest(BaseModel):
    severity: str = Field(..., pattern="^(No visible damage|Minor visible damage|Severe visible damage|Possible structural collapse|Uncertain)$")
    human_verified: bool = True
    human_reviewer_notes: Optional[str] = Field(None, max_length=1000)


class DamageAssessmentOut(BaseModel):
    id: str
    incident_id: str
    evidence_id: Optional[str]
    target_label: str
    severity: str
    confidence: float
    model_used: str
    is_preliminary: bool
    requires_human_review: bool
    human_verified: bool
    human_reviewer_notes: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    region_json: Dict[str, Any]
    provenance: str
    is_demo: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Priority Radar ----------
class PriorityWeights(BaseModel):
    human_presence: float = Field(0.25, ge=0, le=1)
    damage_severity: float = Field(0.25, ge=0, le=1)
    critical_facility_exposure: float = Field(0.20, ge=0, le=1)
    population_exposure: float = Field(0.15, ge=0, le=1)
    road_accessibility: float = Field(0.10, ge=0, le=1)
    evidence_confidence: float = Field(0.05, ge=0, le=1)


class PriorityRecalculateRequest(BaseModel):
    incident_id: str
    weights: PriorityWeights = PriorityWeights()


# ---------- Simulator ----------
class SimulatorRequest(BaseModel):
    incident_id: str
    rescue_teams: int = Field(default=4, ge=0, le=100)
    ambulances: int = Field(default=3, ge=0, le=100)
    supply_units: int = Field(default=5, ge=0, le=200)
    strategy: str = Field(default="priority_first", pattern="^(priority_first|rescue_gap_first|accessibility_constrained)$")
    start_lat: Optional[float] = None
    start_lon: Optional[float] = None


# ---------- Resources ----------
class ResourceCreateRequest(BaseModel):
    incident_id: str
    name: str
    category: str
    quantity: int = Field(..., ge=1, le=10000)
    unit: str = "units"
    base_location: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class ResourceAssignRequest(BaseModel):
    incident_id: str
    resource_id: str
    zone_id: Optional[str] = None
    zone_name: str
    quantity_assigned: int = Field(default=1, ge=1)
    dest_lat: Optional[float] = None
    dest_lon: Optional[float] = None
    rationale: Optional[str] = None


class AssignmentActionRequest(BaseModel):
    status: str = Field(..., pattern="^(recommended|approved|reassigned|cancelled)$")
    zone_id: Optional[str] = None
    zone_name: Optional[str] = Field(None, max_length=160)
    approved_by: Optional[str] = Field("Command Operator", max_length=80)


# ---------- Commander Chat ----------
class CommanderQueryRequest(BaseModel):
    incident_id: str
    question: str = Field(..., min_length=1, max_length=2000)
