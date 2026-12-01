from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
from app.config.settings import BASE_DIR, settings


COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
    "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack",
    "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball",
    "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket",
    "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake",
    "chair", "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop",
    "mouse", "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush",
]

CLASS_COLORS_BGR = {
    "person": (68, 68, 239),
    "car": (246, 130, 59),
    "truck": (212, 182, 6),
    "bus": (11, 158, 245),
    "motorcycle": (129, 185, 16),
    "bicycle": (129, 185, 16),
    "boat": (255, 212, 0),
}


class OnnxYoloEngine:
    """
    Real YOLOv8 ONNX inference engine using OpenCV DNN + NMS.
    Provides accurate 80-class COCO object detection with zero external runtime conflicts.
    """

    def __init__(self, onnx_path: Path) -> None:
        self.model_path = onnx_path
        self.net = cv2.dnn.readNetFromONNX(str(onnx_path))
        self.input_h = 640
        self.input_w = 640

    def predict_frame(self, img_bgr: np.ndarray, conf_threshold: float = 0.30, iou_threshold: float = 0.45) -> List[Dict[str, Any]]:
        h_orig, w_orig = img_bgr.shape[:2]
        scale = min(self.input_w / w_orig, self.input_h / h_orig)
        new_w = int(round(w_orig * scale))
        new_h = int(round(h_orig * scale))
        resized = cv2.resize(img_bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        pad_w = (self.input_w - new_w) / 2.0
        pad_h = (self.input_h - new_h) / 2.0
        top, bottom = int(round(pad_h - 0.1)), int(round(pad_h + 0.1))
        left, right = int(round(pad_w - 0.1)), int(round(pad_w + 0.1))
        canvas = cv2.copyMakeBorder(resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(114, 114, 114))
        canvas = cv2.resize(canvas, (self.input_w, self.input_h))

        blob = cv2.dnn.blobFromImage(canvas, 1.0 / 255.0, (self.input_w, self.input_h), swapRB=True, crop=False)
        self.net.setInput(blob)
        outputs = self.net.forward()
        preds = np.squeeze(outputs)  # Expect [84, 8400] or [8400, 84]
        if preds.ndim != 2:
            return []
        if preds.shape[0] < preds.shape[1]:
            preds = preds.T  # -> [8400, 84]

        boxes_cxcywh = preds[:, :4]
        class_scores = preds[:, 4:]
        class_ids = np.argmax(class_scores, axis=1)
        confidences = np.max(class_scores, axis=1)

        mask = confidences >= conf_threshold
        boxes_cxcywh = boxes_cxcywh[mask]
        class_ids = class_ids[mask]
        confidences = confidences[mask]

        if len(confidences) == 0:
            return []

        xywh_list = []
        raw_boxes = []
        for (cx, cy, bw, bh) in boxes_cxcywh:
            x1 = (cx - bw / 2.0 - left) / scale
            y1 = (cy - bh / 2.0 - top) / scale
            x2 = (cx + bw / 2.0 - left) / scale
            y2 = (cy + bh / 2.0 - top) / scale
            x1 = max(0.0, min(float(w_orig), float(x1)))
            y1 = max(0.0, min(float(h_orig), float(y1)))
            x2 = max(0.0, min(float(w_orig), float(x2)))
            y2 = max(0.0, min(float(h_orig), float(y2)))
            xywh_list.append([x1, y1, max(1.0, x2 - x1), max(1.0, y2 - y1)])
            raw_boxes.append((x1, y1, x2, y2))

        indices = cv2.dnn.NMSBoxes(xywh_list, confidences.tolist(), conf_threshold, iou_threshold)
        detections: List[Dict[str, Any]] = []
        if len(indices) > 0:
            for idx in np.array(indices).flatten():
                cls_id = int(class_ids[idx])
                cls_name = COCO_CLASSES[cls_id] if cls_id < len(COCO_CLASSES) else f"class_{cls_id}"
                x1, y1, x2, y2 = raw_boxes[idx]
                detections.append({
                    "object_class": cls_name,
                    "confidence": round(float(confidences[idx]), 4),
                    "bbox_x1": round(x1, 2),
                    "bbox_y1": round(y1, 2),
                    "bbox_x2": round(x2, 2),
                    "bbox_y2": round(y2, 2),
                    "frame_number": 0,
                    "timestamp_sec": 0.0,
                })
        return detections


class UltralyticsYoloEngine:
    """Wrapper around Ultralytics .pt YOLO weights."""

    def __init__(self, pt_path: str) -> None:
        from ultralytics import YOLO

        self.model_path = Path(pt_path)
        self.model = YOLO(pt_path)

    def predict_frame(self, img_bgr: np.ndarray, conf_threshold: float = 0.30) -> List[Dict[str, Any]]:
        h_orig, w_orig = img_bgr.shape[:2]
        max_dim = 1600
        infer_img = img_bgr
        scale_x = 1.0
        scale_y = 1.0
        if max(h_orig, w_orig) > max_dim:
            ratio = max_dim / float(max(h_orig, w_orig))
            new_w = max(64, int(round(w_orig * ratio)))
            new_h = max(64, int(round(h_orig * ratio)))
            infer_img = cv2.resize(img_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
            scale_x = w_orig / float(new_w)
            scale_y = h_orig / float(new_h)

        results = self.model.predict(source=infer_img, conf=conf_threshold, verbose=False)
        detections: List[Dict[str, Any]] = []
        if results:
            r0 = results[0]
            names = r0.names or {}
            if r0.boxes is not None:
                for box in r0.boxes:
                    cls_id = int(box.cls[0].item())
                    cls_name = str(names.get(cls_id, f"class_{cls_id}"))
                    score = float(box.conf[0].item())
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    detections.append({
                        "object_class": cls_name,
                        "confidence": round(score, 4),
                        "bbox_x1": round(float(x1) * scale_x, 2),
                        "bbox_y1": round(float(y1) * scale_y, 2),
                        "bbox_x2": round(float(x2) * scale_x, 2),
                        "bbox_y2": round(float(y2) * scale_y, 2),
                        "frame_number": 0,
                        "timestamp_sec": 0.0,
                    })
        return detections


_yolo_engine: Optional[Any] = None
_yolo_load_attempted = False
_yolo_load_error: Optional[str] = None


def get_yolo_model() -> Tuple[Any, Optional[str]]:
    global _yolo_engine, _yolo_load_attempted, _yolo_load_error
    if _yolo_engine is not None:
        return _yolo_engine, None
    if _yolo_load_attempted:
        return _yolo_engine, _yolo_load_error

    _yolo_load_attempted = True
    cfg_path = Path(settings.YOLO_MODEL_PATH)
    if not cfg_path.is_absolute():
        cfg_path = BASE_DIR / cfg_path

    # 1. Try Ultralytics PyTorch engine if .pt configured and torch loads cleanly
    pt_err = None
    if cfg_path.suffix.lower() == ".pt":
        try:
            _yolo_engine = UltralyticsYoloEngine(str(cfg_path))
            _yolo_load_error = None
            return _yolo_engine, None
        except Exception as exc:
            pt_err = str(exc)

    # 2. Fallback or explicit ONNX YOLOv8n engine via onnxruntime
    onnx_candidate = cfg_path if cfg_path.suffix.lower() == ".onnx" else (BASE_DIR / "yolov8n.onnx")
    if onnx_candidate.exists():
        try:
            _yolo_engine = OnnxYoloEngine(onnx_candidate)
            _yolo_load_error = None
            return _yolo_engine, None
        except Exception as exc:
            _yolo_load_error = f"YOLO ONNX load failed ({exc})"
            return None, _yolo_load_error

    _yolo_load_error = f"YOLO model unavailable ({pt_err or 'weights not found'})"
    return None, _yolo_load_error


def draw_detections_on_frame(
    frame: np.ndarray,
    detections: List[Dict[str, Any]],
    header_text: Optional[str] = None,
) -> np.ndarray:
    annotated = frame.copy()
    h, w = annotated.shape[:2]
    thickness = max(2, int(round(min(h, w) / 400)))
    font_scale = max(0.5, min(h, w) / 1100.0)

    for det in detections:
        x1 = int(round(det["bbox_x1"]))
        y1 = int(round(det["bbox_y1"]))
        x2 = int(round(det["bbox_x2"]))
        y2 = int(round(det["bbox_y2"]))
        cls_name = str(det["object_class"])
        conf = float(det["confidence"])
        color = CLASS_COLORS_BGR.get(cls_name.lower(), (255, 200, 0))

        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)
        label = f"{cls_name.upper()} {conf * 100:.0f}%"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, max(1, thickness - 1))
        ty1 = max(0, y1 - th - 8)
        cv2.rectangle(annotated, (x1, ty1), (x1 + tw + 10, y1), color, -1)
        cv2.putText(
            annotated,
            label,
            (x1 + 5, max(th + 2, y1 - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (10, 14, 24),
            max(1, thickness - 1),
            cv2.LINE_AA,
        )

    if header_text:
        cv2.rectangle(annotated, (0, 0), (w, 34), (12, 18, 32), -1)
        cv2.putText(
            annotated,
            header_text,
            (12, 23),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (56, 189, 248),
            1,
            cv2.LINE_AA,
        )

    return annotated


def detect_objects_in_image(
    image_path: Path,
    output_annotated_path: Optional[Path] = None,
    conf_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Run real YOLOv8 inference (Ultralytics .pt or ONNX Runtime .onnx) on an image.
    Never returns hardcoded detections as real AI detections.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        return {
            "success": False,
            "model_used": settings.YOLO_MODEL_PATH,
            "detections": [],
            "annotated_path": None,
            "error": "Unable to decode image via OpenCV.",
        }

    engine, load_err = get_yolo_model()
    if engine is None:
        if output_annotated_path is not None:
            notice_img = img.copy()
            cv2.rectangle(notice_img, (0, 0), (notice_img.shape[1], 36), (15, 23, 42), -1)
            cv2.putText(
                notice_img,
                "YOLO WEIGHTS UNAVAILABLE - NO AI DETECTIONS GENERATED",
                (12, 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 180, 255),
                1,
                cv2.LINE_AA,
            )
            cv2.imwrite(str(output_annotated_path), notice_img)
        return {
            "success": False,
            "model_used": settings.YOLO_MODEL_PATH,
            "detections": [],
            "annotated_path": str(output_annotated_path) if output_annotated_path else None,
            "error": load_err or "YOLO weights unavailable.",
        }

    conf = conf_threshold if conf_threshold is not None else settings.YOLO_CONFIDENCE_THRESHOLD
    detections = engine.predict_frame(img, conf_threshold=conf)
    model_label = engine.model_path.name

    saved_path = None
    if output_annotated_path is not None:
        output_annotated_path.parent.mkdir(parents=True, exist_ok=True)
        annotated = draw_detections_on_frame(
            img,
            detections,
            header_text=f"ARES AI | {model_label.upper()} | Detections: {len(detections)}",
        )
        cv2.imwrite(str(output_annotated_path), annotated)
        saved_path = str(output_annotated_path)

    return {
        "success": True,
        "model_used": model_label,
        "detections": detections,
        "annotated_path": saved_path,
        "error": None,
    }
