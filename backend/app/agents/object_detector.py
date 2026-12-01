from pathlib import Path
from sqlalchemy.orm import Session
from app.agents.base import AgentInput, AgentOutput, BaseAgent
from app.config.settings import settings
from app.geospatial.georeferencer import georeference_detection
from app.models.orm import EvidenceFile, UAVDetection
from app.services.ledger_service import add_ledger_entry
from app.vision.detector import detect_objects_in_image


class ObjectDetectionAgent(BaseAgent):
    name = "Object Detection Agent"
    role = "YOLO Computer Vision & Georeferencing"
    step_order = 2

    async def run(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        inc_id = agent_input.incident_id
        images = (
            db.query(EvidenceFile)
            .filter(EvidenceFile.incident_id == inc_id, EvidenceFile.file_type == "image")
            .all()
        )
        existing_dets = db.query(UAVDetection).filter(UAVDetection.incident_id == inc_id).all()

        new_detections = 0
        warnings = []
        refs = [img.id for img in images]

        for img in images:
            # Skip re-running if already processed or demo
            if img.processing_status == "completed" or img.is_demo:
                continue

            src_path = Path(img.file_path)
            if not src_path.exists():
                warnings.append(f"Missing file on disk: {img.original_filename}")
                continue

            out_dir = settings.processed_path / "annotated" / inc_id
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / f"ann_{src_path.stem}.jpg"

            res = detect_objects_in_image(src_path, output_annotated_path=out_path)
            if res.get("annotated_path"):
                img.annotated_path = res["annotated_path"]

            if not res.get("success"):
                warnings.append(f"{img.original_filename}: {res.get('error')}")
                img.processing_status = "completed"
                img.error_message = res.get("error")
                continue

            exif_meta = dict(img.exif_json or {})
            exif_meta["gps_lat"] = img.gps_lat
            exif_meta["gps_lon"] = img.gps_lon
            exif_meta["altitude_m"] = img.altitude_m

            for d in res["detections"]:
                geo = georeference_detection(
                    exif_meta=exif_meta,
                    image_width=img.width,
                    image_height=img.height,
                    bbox_x1=d["bbox_x1"],
                    bbox_y1=d["bbox_y1"],
                    bbox_x2=d["bbox_x2"],
                    bbox_y2=d["bbox_y2"],
                    coverage_polygon=img.coverage_polygon_json,
                )
                det_row = UAVDetection(
                    incident_id=inc_id,
                    evidence_id=img.id,
                    object_class=d["object_class"],
                    confidence=d["confidence"],
                    bbox_x1=d["bbox_x1"],
                    bbox_y1=d["bbox_y1"],
                    bbox_x2=d["bbox_x2"],
                    bbox_y2=d["bbox_y2"],
                    frame_number=0,
                    timestamp_sec=0.0,
                    latitude=geo.get("latitude"),
                    longitude=geo.get("longitude"),
                    georef_method=geo.get("georef_method", "Location Unavailable"),
                    location_quality=geo.get("location_quality", "Location Unavailable"),
                    source_file=img.original_filename,
                    priority_level="HIGH" if d["object_class"].lower() == "person" else "MODERATE",
                    model_name=res["model_used"],
                    is_demo=img.is_demo,
                )
                db.add(det_row)
                add_ledger_entry(
                    db=db,
                    incident_id=inc_id,
                    observation=f"Possible {d['object_class']} detected",
                    source=f"{img.category}: {img.original_filename}",
                    method=f"YOLO ({res['model_used']}) + {geo.get('georef_method')}",
                    classification="MODEL DETECTED",
                    location_quality=geo.get("location_quality", "Location Unavailable"),
                    model_confidence=d["confidence"],
                    acquisition_or_timestamp=img.capture_timestamp or str(img.uploaded_at),
                    verification_status="Requires field verification",
                    reference_id=img.id,
                    is_demo=img.is_demo,
                )
                new_detections += 1

            img.processing_status = "completed"
            img.processing_progress = 100

        db.flush()
        all_dets = db.query(UAVDetection).filter(UAVDetection.incident_id == inc_id).all()
        counts = {}
        for d in all_dets:
            counts[d.object_class] = counts.get(d.object_class, 0) + 1

        logs = [
            f"Inspected {len(images)} image evidence file(s); newly detected {new_detections} object(s).",
            f"Cumulative detections across incident: {len(all_dets)} ({counts or 'None'}).",
        ]
        if warnings:
            logs.extend([f"Notice: {w}" for w in warnings])

        return AgentOutput(
            agent_name=self.name,
            agent_role=self.role,
            step_order=self.step_order,
            status="completed",
            input_summary={"image_files": len(images), "existing_detections": len(existing_dets)},
            output_data={
                "new_detections": new_detections,
                "total_detections": len(all_dets),
                "class_distribution": counts,
                "warnings": warnings,
            },
            logs=logs,
            confidence=0.82 if all_dets else 0.5,
            limitations=(
                "; ".join(warnings)
                if warnings
                else "Generic COCO YOLO weights detect people/vehicles, not structural collapse."
            ),
            evidence_refs=refs,
        )
