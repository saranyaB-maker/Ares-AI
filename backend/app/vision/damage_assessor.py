from pathlib import Path
from typing import Any, Dict, List
import cv2
import numpy as np
from app.config.settings import settings


SEVERITY_LEVELS = [
    "No visible damage",
    "Minor visible damage",
    "Severe visible damage",
    "Possible structural collapse",
    "Uncertain",
]


def assess_structural_damage(
    image_path: Path,
    disaster_type: str = "other",
    detections: List[Dict[str, Any]] | None = None,
) -> List[Dict[str, Any]]:
    """
    Separate damage assessment service.
    Does NOT pretend generic YOLO object detection is a structural damage classifier.
    If a validated structural damage model is not configured (DAMAGE_MODEL_PATH),
    runs a transparent visual entropy/edge-fragmentation preliminary assessment and
    marks every result `is_preliminary=True` and `requires_human_review=True`.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        return [{
            "target_label": "Evidence Frame",
            "severity": "Uncertain",
            "confidence": 0.0,
            "model_used": "None (image unreadable)",
            "is_preliminary": True,
            "requires_human_review": True,
            "region_json": {},
            "provenance": f"Image {image_path.name} could not be decoded.",
        }]

    # If a validated custom damage model is configured and exists on disk, load via Ultralytics/classification
    if settings.DAMAGE_MODEL_PATH and Path(settings.DAMAGE_MODEL_PATH).exists():
        try:
            from ultralytics import YOLO
            dmg_model = YOLO(settings.DAMAGE_MODEL_PATH)
            res = dmg_model.predict(source=img, verbose=False)
            if res and hasattr(res[0], "probs") and res[0].probs is not None:
                top_idx = int(res[0].probs.top1)
                top_conf = float(res[0].probs.top1conf)
                cls_name = res[0].names.get(top_idx, "Uncertain")
                return [{
                    "target_label": "Full Scene Assessment",
                    "severity": cls_name if cls_name in SEVERITY_LEVELS else "Uncertain",
                    "confidence": round(top_conf, 3),
                    "model_used": f"Configured Damage Model ({Path(settings.DAMAGE_MODEL_PATH).name})",
                    "is_preliminary": False,
                    "requires_human_review": top_conf < 0.75,
                    "region_json": {"scope": "full_frame"},
                    "provenance": f"Classified by {Path(settings.DAMAGE_MODEL_PATH).name} on {image_path.name}",
                }]
        except Exception:
            pass

    # Preliminary transparent visual heuristic (edge fragmentation + rubble texture variance + water tint for floods)
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.mean(edges > 0))
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    # Check high-frequency fragmentation across a 2x2 grid so we give regional observations
    assessments: List[Dict[str, Any]] = []
    grid_labels = ["Northwest Sector", "Northeast Sector", "Southwest Sector", "Southeast Sector"]
    half_h, half_w = h // 2, w // 2
    sectors = [
        (0, 0, half_w, half_h, grid_labels[0]),
        (half_w, 0, w, half_h, grid_labels[1]),
        (0, half_h, half_w, h, grid_labels[2]),
        (half_w, half_h, w, h, grid_labels[3]),
    ]

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    for x1, y1, x2, y2, label in sectors:
        sub_gray = gray[y1:y2, x1:x2]
        sub_edges = edges[y1:y2, x1:x2]
        sub_hsv = hsv[y1:y2, x1:x2]
        if sub_gray.size == 0:
            continue

        e_dens = float(np.mean(sub_edges > 0))
        tex_std = float(np.std(sub_gray))
        # Muddy/turbid water or smoke/char indicators
        low_sat_dark = float(np.mean((sub_hsv[:, :, 1] < 80) & (sub_hsv[:, :, 2] < 130)))
        warm_fire = float(np.mean((sub_hsv[:, :, 0] < 22) & (sub_hsv[:, :, 1] > 120) & (sub_hsv[:, :, 2] > 150)))

        # Map visual disorder metrics transparently — never overclaiming collapse
        if disaster_type == "fire" and warm_fire > 0.08:
            severity = "Severe visible damage"
            conf = 0.56
            reason = f"Thermal/flame chromatic concentration ({warm_fire*100:.1f}%) with high texture variance"
        elif disaster_type == "flood" and low_sat_dark > 0.45 and e_dens < 0.07:
            severity = "Minor visible damage"
            conf = 0.52
            reason = f"Broad low-texture dark/turbid surface ({low_sat_dark*100:.1f}%), possible standing water"
        elif e_dens > 0.16 and tex_std > 58:
            severity = "Possible structural collapse"
            conf = 0.48
            reason = f"Extreme edge fragmentation ({e_dens*100:.1f}%) & high contrast variance ({tex_std:.1f}); possible debris"
        elif e_dens > 0.11 and tex_std > 46:
            severity = "Severe visible damage"
            conf = 0.45
            reason = f"Elevated structural edge irregularity ({e_dens*100:.1f}%)"
        elif e_dens > 0.06:
            severity = "Uncertain"
            conf = 0.38
            reason = "Moderate visual complexity; requires human inspection to distinguish undamaged clutter from damage"
        else:
            severity = "No visible damage"
            conf = 0.44
            reason = f"Low surface fragmentation ({e_dens*100:.1f}%); no obvious rubble signature"

        assessments.append({
            "target_label": label,
            "severity": severity,
            "confidence": round(conf, 2),
            "model_used": "Preliminary Visual Texture/Edge Heuristic (No validated structural damage model configured)",
            "is_preliminary": True,
            "requires_human_review": True,
            "region_json": {
                "bbox": [x1, y1, x2, y2],
                "edge_density": round(e_dens, 4),
                "laplacian_var": round(lap_var, 1),
            },
            "provenance": f"{image_path.name} [{label}]: {reason}. Preliminary heuristic only — human verification required.",
        })

    return assessments
