from pathlib import Path
from typing import Any, Dict
import cv2
import numpy as np


def run_temporal_change_detection(
    before_path: Path,
    after_path: Path,
    output_heatmap_path: Path,
    output_overlay_path: Path,
) -> Dict[str, Any]:
    """
    Compare a pre-disaster and post-disaster image.
    Attempts ORB homography alignment; if insufficient matches exist, resizes consistently
    and explicitly discloses that measurements are not geographically/pixel aligned.
    """
    img_before = cv2.imread(str(before_path))
    img_after = cv2.imread(str(after_path))
    if img_before is None or img_after is None:
        return {
            "success": False,
            "error": "Could not decode before or after image.",
            "alignment_status": "unaligned",
        }

    # Resize to common working resolution preserving after's aspect ratio up to 1024px wide
    target_h, target_w = img_after.shape[:2]
    if target_w > 1024:
        scale = 1024.0 / target_w
        target_w = 1024
        target_h = max(64, int(round(target_h * scale)))
        img_after = cv2.resize(img_after, (target_w, target_h), interpolation=cv2.INTER_AREA)

    img_before_resized = cv2.resize(img_before, (target_w, target_h), interpolation=cv2.INTER_AREA)

    gray_before = cv2.cvtColor(img_before_resized, cv2.COLOR_BGR2GRAY)
    gray_after = cv2.cvtColor(img_after, cv2.COLOR_BGR2GRAY)

    # Attempt ORB feature alignment
    alignment_status = "resized_only_unaligned_geo"
    aligned_before = img_before_resized
    inlier_count = 0

    try:
        orb = cv2.ORB_create(nfeatures=800)
        kp1, des1 = orb.detectAndCompute(gray_before, None)
        kp2, des2 = orb.detectAndCompute(gray_after, None)
        if des1 is not None and des2 is not None and len(kp1) >= 12 and len(kp2) >= 12:
            matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = sorted(matcher.match(des1, des2), key=lambda m: m.distance)[:80]
            if len(matches) >= 12:
                src_pts = np.float32([kp1[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
                H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
                if H is not None and mask is not None:
                    inlier_count = int(mask.sum())
                    if inlier_count >= 10:
                        aligned_before = cv2.warpPerspective(img_before_resized, H, (target_w, target_h))
                        alignment_status = "aligned_homography"
    except Exception:
        alignment_status = "resized_only_unaligned_geo"

    # Compute structural & chromatic difference
    blur_b = cv2.GaussianBlur(aligned_before, (5, 5), 0)
    blur_a = cv2.GaussianBlur(img_after, (5, 5), 0)
    diff = cv2.absdiff(blur_b, blur_a)
    diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)

    # Normalize & threshold meaningful changes
    norm_diff = cv2.normalize(diff_gray, None, 0, 255, cv2.NORM_MINMAX)
    _, thresh = cv2.threshold(norm_diff, 42, 255, cv2.THRESH_BINARY)
    kernel = np.ones((5, 5), np.uint8)
    clean_mask = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
    clean_mask = cv2.morphologyEx(clean_mask, cv2.MORPH_CLOSE, kernel)

    change_pct = float(np.mean(clean_mask > 0) * 100.0)
    mean_delta = float(np.mean(diff_gray) / 255.0)

    # Heatmap visualization
    heatmap = cv2.applyColorMap(norm_diff, cv2.COLORMAP_TURBO)
    output_heatmap_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_heatmap_path), heatmap)

    # Highlighted contours overlay on post-disaster image
    overlay = img_after.copy()
    contours, _ = cv2.findContours(clean_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    changed_regions = []
    min_area = (target_w * target_h) * 0.002
    for idx, cnt in enumerate(contours):
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue
        x, y, cw, ch = cv2.boundingRect(cnt)
        cv2.rectangle(overlay, (x, y), (x + cw, y + ch), (0, 210, 255), 2)
        changed_regions.append({
            "region_id": f"CHG-{idx + 1}",
            "bbox": [int(x), int(y), int(x + cw), int(y + ch)],
            "area_px": int(area),
            "area_pct": round((area / (target_w * target_h)) * 100.0, 2),
        })

    # Tint changed pixels semi-transparently
    tint = overlay.copy()
    tint[clean_mask > 0] = (0, 90, 255)
    blended = cv2.addWeighted(overlay, 0.72, tint, 0.28, 0)
    cv2.imwrite(str(output_overlay_path), blended)

    disclosure = (
        f"Homography aligned ({inlier_count} ORB inliers). Visual change does not prove structural damage; field verification required."
        if alignment_status == "aligned_homography"
        else "Images could not be reliably aligned via feature homography (resized only). Quantitative change measurements are NOT geographically comparable."
    )

    return {
        "success": True,
        "alignment_status": alignment_status,
        "inlier_count": inlier_count,
        "change_percentage": round(change_pct, 2),
        "mean_delta": round(mean_delta, 4),
        "changed_regions": changed_regions[:25],
        "heatmap_path": str(output_heatmap_path),
        "overlay_path": str(output_overlay_path),
        "uncertainty_note": disclosure,
    }
