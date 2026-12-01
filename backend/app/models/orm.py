import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Float, Integer, Boolean, DateTime, Text, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


def gen_id(prefix: str = "") -> str:
    uid = uuid.uuid4().hex[:10]
    return f"{prefix}-{uid}" if prefix else uid


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: gen_id("usr"))
    name = Column(String, nullable=False, default="Command Operator")
    email = Column(String, unique=True, nullable=False, default="operator@ares-ai.local")
    role = Column(String, nullable=False, default="commander")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Incident(Base):
    __tablename__ = "incidents"
    id = Column(String, primary_key=True, default=lambda: gen_id("INC"))
    title = Column(String, nullable=False)
    disaster_type = Column(String, nullable=False)  # flood, earthquake, cyclone, landslide, fire, infrastructure_collapse, other
    location_name = Column(String, nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    geocoding_source = Column(String, default="unavailable")
    status = Column(String, default="active")  # active, monitoring, closed
    activation_stage = Column(String, default="INCIDENT REGISTERED")
    timeline_json = Column(JSON, default=list)
    weather_json = Column(JSON, default=dict)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    evidence_files = relationship("EvidenceFile", back_populates="incident", cascade="all, delete-orphan")
    satellite_analyses = relationship("SatelliteAnalysis", back_populates="incident", cascade="all, delete-orphan")
    detections = relationship("UAVDetection", back_populates="incident", cascade="all, delete-orphan")
    damage_assessments = relationship("DamageAssessment", back_populates="incident", cascade="all, delete-orphan")
    geospatial_records = relationship("GeospatialRecord", back_populates="incident", cascade="all, delete-orphan")
    agent_executions = relationship("AgentExecution", back_populates="incident", cascade="all, delete-orphan")
    risk_assessments = relationship("RiskAssessment", back_populates="incident", cascade="all, delete-orphan")
    rescue_gaps = relationship("RescueGap", back_populates="incident", cascade="all, delete-orphan")
    facilities = relationship("EmergencyFacility", back_populates="incident", cascade="all, delete-orphan")
    resources = relationship("Resource", back_populates="incident", cascade="all, delete-orphan")
    assignments = relationship("ResourceAssignment", back_populates="incident", cascade="all, delete-orphan", passive_deletes=True)
    recommendations = relationship("RescueRecommendation", back_populates="incident", cascade="all, delete-orphan")
    reports = relationship("MissionReport", back_populates="incident", cascade="all, delete-orphan")
    ledger_entries = relationship("EvidenceLedgerEntry", back_populates="incident", cascade="all, delete-orphan")


class EvidenceFile(Base):
    __tablename__ = "evidence_files"
    id = Column(String, primary_key=True, default=lambda: gen_id("EVD"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    annotated_path = Column(String, nullable=True)
    file_type = Column(String, nullable=False)  # image, video, csv, geojson
    category = Column(String, nullable=False, default="drone_photo")  # drone_photo, drone_video, satellite_image, historical_photo, flight_log, geo_data
    source = Column(String, nullable=False, default="UAV Upload")
    file_size_bytes = Column(Integer, default=0)
    processing_status = Column(String, default="uploaded")  # uploaded, processing, completed, failed
    metadata_status = Column(String, default="unavailable")  # verified_exif, partial_exif, unavailable
    exif_json = Column(JSON, default=dict)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    duration_sec = Column(Float, nullable=True)
    fps = Column(Float, nullable=True)
    gps_lat = Column(Float, nullable=True)
    gps_lon = Column(Float, nullable=True)
    altitude_m = Column(Float, nullable=True)
    camera_make = Column(String, nullable=True)
    camera_model = Column(String, nullable=True)
    capture_timestamp = Column(String, nullable=True)
    coverage_polygon_json = Column(JSON, nullable=True)
    detection_timeline_json = Column(JSON, default=list)
    processing_progress = Column(Integer, default=0)
    error_message = Column(String, nullable=True)
    is_demo = Column(Boolean, default=False, index=True)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="evidence_files")
    detections = relationship("UAVDetection", back_populates="evidence_file", cascade="all, delete-orphan")


class SatelliteAnalysis(Base):
    __tablename__ = "satellite_analyses"
    id = Column(String, primary_key=True, default=lambda: gen_id("SAT"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset = Column(String, nullable=False, default="Sentinel-2 / Optical Upload")
    pre_acquisition_date = Column(String, nullable=False)
    post_acquisition_date = Column(String, nullable=False)
    is_historical = Column(Boolean, default=True)
    index_method = Column(String, nullable=False, default="NDWI / Visual Change")
    affected_area_sqkm = Column(Float, default=0.0)
    change_percentage = Column(Float, default=0.0)
    mean_index_delta = Column(Float, default=0.0)
    alignment_status = Column(String, default="aligned")  # aligned, resized_unverified_geo, unaligned
    pre_image_path = Column(String, nullable=True)
    post_image_path = Column(String, nullable=True)
    diff_heatmap_path = Column(String, nullable=True)
    flood_overlay_path = Column(String, nullable=True)
    geojson_overlay = Column(JSON, default=dict)
    uncertainty_note = Column(Text, default="Visual/spectral change indicates potential surface alteration; field verification required.")
    status = Column(String, default="completed")
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="satellite_analyses")


class UAVDetection(Base):
    __tablename__ = "uav_detections"
    id = Column(String, primary_key=True, default=lambda: gen_id("DET"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id = Column(String, ForeignKey("evidence_files.id", ondelete="CASCADE"), nullable=False, index=True)
    object_class = Column(String, nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    bbox_x1 = Column(Float, nullable=False)
    bbox_y1 = Column(Float, nullable=False)
    bbox_x2 = Column(Float, nullable=False)
    bbox_y2 = Column(Float, nullable=False)
    frame_number = Column(Integer, default=0)
    timestamp_sec = Column(Float, default=0.0)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    georef_method = Column(String, default="Location Unavailable")
    location_quality = Column(String, default="Location Unavailable")  # Verified Metadata, Estimated Projection, User-Provided Reference, Location Unavailable
    source_file = Column(String, nullable=False)
    priority_level = Column(String, default="MODERATE")
    model_name = Column(String, default="yolov8n")
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="detections")
    evidence_file = relationship("EvidenceFile", back_populates="detections")


class DamageAssessment(Base):
    __tablename__ = "damage_assessments"
    id = Column(String, primary_key=True, default=lambda: gen_id("DMG"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id = Column(String, ForeignKey("evidence_files.id", ondelete="SET NULL"), nullable=True)
    target_label = Column(String, default="Observed Structure / Sector")
    severity = Column(String, nullable=False)  # No visible damage, Minor visible damage, Severe visible damage, Possible structural collapse, Uncertain
    confidence = Column(Float, default=0.0)
    model_used = Column(String, default="Heuristic Visual Texture/Edge Preliminary Classifier (No validated structural model configured)")
    is_preliminary = Column(Boolean, default=True)
    requires_human_review = Column(Boolean, default=True)
    human_verified = Column(Boolean, default=False)
    human_reviewer_notes = Column(Text, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    region_json = Column(JSON, default=dict)
    provenance = Column(String, nullable=False)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="damage_assessments")


class GeospatialRecord(Base):
    __tablename__ = "geospatial_records"
    id = Column(String, primary_key=True, default=lambda: gen_id("GEO"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    record_type = Column(String, nullable=False)  # detection_point, flood_polygon, coverage_area, blocked_road, route
    name = Column(String, nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    geometry_geojson = Column(JSON, default=dict)
    properties_json = Column(JSON, default=dict)
    source = Column(String, nullable=False)
    location_quality = Column(String, default="Estimated Projection")
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="geospatial_records")


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    id = Column(String, primary_key=True, default=lambda: gen_id("AGT"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name = Column(String, nullable=False)
    agent_role = Column(String, nullable=False)
    step_order = Column(Integer, nullable=False)
    status = Column(String, default="pending")  # pending, running, completed, failed, skipped
    processing_time_ms = Column(Integer, default=0)
    input_summary = Column(JSON, default=dict)
    output_json = Column(JSON, default=dict)
    logs_json = Column(JSON, default=list)
    confidence = Column(Float, default=0.0)
    limitations = Column(Text, default="")
    error_message = Column(Text, nullable=True)
    evidence_refs_json = Column(JSON, default=list)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="agent_executions")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id = Column(String, primary_key=True, default=lambda: gen_id("RSK"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_code = Column(String, nullable=False)
    zone_name = Column(String, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    radius_m = Column(Float, default=350.0)
    priority_score = Column(Float, nullable=False)
    risk_category = Column(String, nullable=False, index=True)  # CRITICAL, HIGH, MODERATE, LOW
    weights_json = Column(JSON, default=dict)
    factors_json = Column(JSON, default=dict)
    missing_factors_json = Column(JSON, default=list)
    detected_people = Column(Integer, default=0)
    damage_observations = Column(Integer, default=0)
    accessibility_status = Column(String, default="Unverified")
    recommended_action = Column(Text, nullable=False)
    confidence_score = Column(Float, default=0.0)
    explanation_text = Column(Text, nullable=True)
    supporting_evidence_json = Column(JSON, default=list)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="risk_assessments")


class RescueGap(Base):
    __tablename__ = "rescue_gaps"
    id = Column(String, primary_key=True, default=lambda: gen_id("GAP"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id = Column(String, nullable=True)
    zone_name = Column(String, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    gap_score = Column(Float, nullable=False)  # 0-100
    gap_category = Column(String, nullable=False)  # SEVERE GAP, ELEVATED GAP, MODERATE GAP, ADEQUATELY COVERED
    nearest_facility_name = Column(String, nullable=True)
    nearest_facility_km = Column(Float, nullable=True)
    road_access_status = Column(String, default="Unverified")
    flags_json = Column(JSON, default=list)
    rationale = Column(Text, nullable=False)
    availability_disclaimer = Column(String, default="Facility presence does not verify bed, ambulance, or team availability.")
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="rescue_gaps")


class EmergencyFacility(Base):
    __tablename__ = "emergency_facilities"
    id = Column(String, primary_key=True, default=lambda: gen_id("FAC"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)
    facility_type = Column(String, nullable=False)  # hospital, fire_station, shelter, clinic, police
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    address = Column(String, default="Address unavailable")
    distance_km = Column(Float, nullable=True)
    travel_time_min = Column(Float, nullable=True)
    source = Column(String, default="OpenStreetMap Overpass")
    availability_note = Column(String, default="Real-time bed/crew availability not verified")
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="facilities")


class Resource(Base):
    __tablename__ = "resources"
    id = Column(String, primary_key=True, default=lambda: gen_id("RES"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)
    category = Column(String, nullable=False)  # ambulance, rescue_team, fire_team, medical_supply, boat, emergency_food, water_supply, rescue_equipment
    quantity = Column(Integer, default=1)
    available_quantity = Column(Integer, default=1)
    unit = Column(String, default="units")
    base_location = Column(String, nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    status = Column(String, default="available")  # available, assigned, staged
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="resources")


class ResourceAssignment(Base):
    __tablename__ = "resource_assignments"
    id = Column(String, primary_key=True, default=lambda: gen_id("ASN"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_id = Column(String, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False)
    zone_id = Column(String, nullable=True)
    zone_name = Column(String, nullable=False)
    quantity_assigned = Column(Integer, default=1)
    status = Column(String, default="recommended")  # recommended, approved, reassigned, cancelled
    route_distance_km = Column(Float, nullable=True)
    route_duration_min = Column(Float, nullable=True)
    route_geojson = Column(JSON, default=dict)
    route_source = Column(String, default="unavailable")
    route_safety_note = Column(String, default="Road safety NOT independently verified; field reconnaissance required.")
    rationale = Column(Text, nullable=False)
    approved_by = Column(String, nullable=True)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="assignments")


class RescueRecommendation(Base):
    __tablename__ = "rescue_recommendations"
    id = Column(String, primary_key=True, default=lambda: gen_id("REC"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id = Column(String, nullable=True)
    title = Column(String, nullable=False)
    priority_level = Column(String, default="HIGH")
    action_type = Column(String, default="Field Reconnaissance & Rescue")
    summary = Column(Text, nullable=False)
    source_trail_json = Column(JSON, default=list)
    status_classification = Column(String, default="REQUIRES VERIFICATION")
    confidence = Column(Float, default=0.0)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="recommendations")


class EvidenceLedgerEntry(Base):
    __tablename__ = "evidence_ledger_entries"
    id = Column(String, primary_key=True, default=lambda: gen_id("LDG"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    observation = Column(Text, nullable=False)
    source = Column(String, nullable=False)
    method = Column(String, nullable=False)
    model_confidence = Column(Float, nullable=True)
    location_quality = Column(String, default="Location Unavailable")
    acquisition_or_timestamp = Column(String, nullable=True)
    classification = Column(String, nullable=False)  # VERIFIED, MODEL DETECTED, ESTIMATED, USER PROVIDED, UNAVAILABLE, REQUIRES VERIFICATION
    verification_status = Column(String, default="Requires field verification")
    reference_id = Column(String, nullable=True)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="ledger_entries")


class MissionReport(Base):
    __tablename__ = "mission_reports"
    id = Column(String, primary_key=True, default=lambda: gen_id("RPT"))
    incident_id = Column(String, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String, nullable=False)
    report_type = Column(String, default="full_mission_briefing")
    pdf_path = Column(String, nullable=True)
    csv_path = Column(String, nullable=True)
    geojson_path = Column(String, nullable=True)
    summary_json = Column(JSON, default=dict)
    is_demo = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incident = relationship("Incident", back_populates="reports")


class SystemIntegration(Base):
    __tablename__ = "system_integrations"
    id = Column(String, primary_key=True, default=lambda: gen_id("INT"))
    integration_key = Column(String, unique=True, nullable=False)
    display_name = Column(String, nullable=False)
    configured = Column(Boolean, default=False)
    connected = Column(Boolean, default=False)
    status_message = Column(String, default="Not tested")
    last_checked_at = Column(DateTime(timezone=True), default=utcnow)
