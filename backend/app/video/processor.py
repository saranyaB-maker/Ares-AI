import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import cv2
from app.config.settings import settings
from app.vision.detector import draw_detections_on_frame, get_yolo_model


def _transcode_to_h264(raw_mp4: Path, final_mp4: Path) -> bool:
    """Use imageio-ffmpeg (or system ffmpeg) to produce browser-playable H.264 MP4."""
    ffmpeg_exe = None
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg_exe = "ffmpeg"

    try:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            str(raw_mp4),
            "-vcodec",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=180, shell=False)
        return res.returncode == 0 and final_mp4.exists() and final_mp4.stat().st_size > 0
    except Exception:
        return False


def process_uav_video(
    video_path: Path,
    output_video_path: Path,
    progress_cb: Optional[Callable[[int], None]] = None,
    sample_stride: int = 5,
) -> Dict[str, Any]:
    """
    Extract frames, run YOLO object detection, draw bounding boxes + timestamps,
    reconstruct annotated video, and return detection timeline & metadata.
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {"success": False, "error": f"Unable to open video {video_path.name}"}

    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    if fps <= 0 or fps > 120:
        fps = 24.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 360)
    duration_sec = round(total_frames / fps, 2) if total_frames > 0 else 0.0

    model, model_err = get_yolo_model()

    output_video_path.parent.mkdir(parents=True, exist_ok=True)
    raw_temp = output_video_path.with_name(output_video_path.stem + "_raw.mp4")
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(raw_temp), fourcc, fps, (width, height))

    all_detections: List[Dict[str, Any]] = []
    timeline: List[Dict[str, Any]] = []
    last_frame_dets: List[Dict[str, Any]] = []
    frame_idx = 0
    max_frames_cap = min(total_frames, 900) if total_frames > 0 else 900

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame_idx >= max_frames_cap:
                break

            timestamp_sec = round(frame_idx / fps, 2)
            if frame_idx % max(1, sample_stride) == 0:
                current_dets: List[Dict[str, Any]] = []
                if model is not None:
                    frame_preds = model.predict_frame(
                        frame,
                        conf_threshold=settings.YOLO_CONFIDENCE_THRESHOLD,
                    )
                    for det_obj in frame_preds:
                        det_obj["frame_number"] = frame_idx
                        det_obj["timestamp_sec"] = timestamp_sec
                        current_dets.append(det_obj)
                        all_detections.append(dict(det_obj))

                last_frame_dets = current_dets
                counts: Dict[str, int] = {}
                for d in current_dets:
                    counts[d["object_class"]] = counts.get(d["object_class"], 0) + 1
                timeline.append({
                    "frame_number": frame_idx,
                    "timestamp_sec": timestamp_sec,
                    "total_objects": len(current_dets),
                    "counts": counts,
                })

            header = (
                f"ARES AI UAV | T+{timestamp_sec:05.2f}s | Frame {frame_idx:04d} | "
                + (f"Objects: {len(last_frame_dets)}" if model is not None else "YOLO weights unavailable")
            )
            annotated_frame = draw_detections_on_frame(frame, last_frame_dets, header_text=header)
            writer.write(annotated_frame)

            frame_idx += 1
            if progress_cb and max_frames_cap > 0 and frame_idx % 15 == 0:
                pct = min(90, int((frame_idx / max_frames_cap) * 90))
                progress_cb(pct)
    finally:
        cap.release()
        writer.release()

    # Transcode to browser-friendly H.264 MP4
    transcoded = _transcode_to_h264(raw_temp, output_video_path)
    if transcoded:
        raw_temp.unlink(missing_ok=True)
    else:
        if raw_temp.exists():
            raw_temp.replace(output_video_path)

    if progress_cb:
        progress_cb(100)

    return {
        "success": True,
        "width": width,
        "height": height,
        "fps": round(fps, 2),
        "frames_processed": frame_idx,
        "duration_sec": duration_sec,
        "annotated_path": str(output_video_path),
        "detections": all_detections,
        "timeline": timeline,
        "model_used": model.model_path.name if model is not None else "unavailable",
        "model_warning": model_err,
    }
