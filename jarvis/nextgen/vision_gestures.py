"""Features #1 (Hand Gesture Control), #2 (Air Mouse), #5 (Camera Object Recognition), #6 (Digital Whiteboard)."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from jarvis.config import DATA_DIR


# --- #1 & #2: Hand Gesture Classifier & Air Mouse Coordinate Mapper ---
def classify_hand_gesture(landmarks: list[tuple[float, float]]) -> str:
    """Classify basic hand gesture from normalized MediaPipe-style 21 landmarks.

    Pure math — works in tests without camera hardware.
    """
    if len(landmarks) < 21:
        return "unknown"
    thumb_tip, index_tip, middle_tip, ring_tip, pinky_tip = (
        landmarks[4], landmarks[8], landmarks[12], landmarks[16], landmarks[20]
    )
    index_pip, middle_pip, ring_pip, pinky_pip = (
        landmarks[6], landmarks[10], landmarks[14], landmarks[18]
    )

    pinch_dist = math.hypot(thumb_tip[0] - index_tip[0], thumb_tip[1] - index_tip[1])
    if pinch_dist < 0.045:
        return "pinch_click"

    extended = [
        index_tip[1] < index_pip[1],
        middle_tip[1] < middle_pip[1],
        ring_tip[1] < ring_pip[1],
        pinky_tip[1] < pinky_pip[1],
    ]
    if all(extended):
        return "open_palm_pause"
    if not any(extended):
        return "fist_stop"
    if extended[0] and not any(extended[1:]):
        return "index_move"
    if extended[0] and extended[1] and not extended[2] and not extended[3]:
        return "peace_scroll"
    return "neutral"


def map_air_mouse_coords(norm_x: float, norm_y: float, screen_w: int = 1920, screen_h: int = 1080) -> tuple[int, int]:
    """Map normalized camera finger coordinates (0..1) to screen pixels."""
    x = int(max(0.0, min(1.0, norm_x)) * screen_w)
    y = int(max(0.0, min(1.0, norm_y)) * screen_h)
    return x, y


def gesture_air_mouse_status() -> dict[str, Any]:
    """Check whether optional webcam gesture dependencies are installed."""
    has_cv2 = has_mp = False
    try:
        import cv2  # noqa: F401
        has_cv2 = True
    except ImportError:
        pass
    try:
        import mediapipe  # noqa: F401
        has_mp = True
    except ImportError:
        pass
    return {
        "success": True,
        "opencv_installed": has_cv2,
        "mediapipe_installed": has_mp,
        "ready_for_webcam": has_cv2 and has_mp,
        "note": (
            "Webcam Hand Gesture & Air Mouse ready!"
            if (has_cv2 and has_mp)
            else "Optional install needed: `pip install opencv-python mediapipe` (not auto-installed to protect 3.8 GB RAM)."
        ),
    }


# --- #5: Camera Object Recognition (temp snapshot + optional model) ---
def capture_camera_frame(save_path: str | Path | None = None) -> dict[str, Any]:
    try:
        import cv2
    except ImportError:
        return {
            "success": False,
            "error": "opencv-python not installed. Run `pip install opencv-python` to enable webcam object recognition.",
        }
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        return {"success": False, "error": "No webcam detected or camera permission blocked."}
    try:
        ok, frame = cap.read()
        if not ok:
            return {"success": False, "error": "Failed to read frame from webcam."}
        out = Path(save_path) if save_path else (DATA_DIR / "screenshots" / "camera_tmp.jpg")
        out.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out), frame)
        return {"success": True, "path": str(out), "note": "Temp camera snapshot captured (ready for local/Gemini vision model)."}
    finally:
        cap.release()


# --- #6: Digital Whiteboard (Text/ASCII Wireframe -> Real Responsive HTML/CSS) ---
def wireframe_to_code(sketch_text: str, title: str = "Whiteboard Layout") -> dict[str, Any]:
    """Convert simple whiteboard wireframe lines (e.g. '[Navbar]', '[Hero]', '[Card][Card][Card]', '[Footer]') into HTML+CSS."""
    raw_lines = [ln.strip() for ln in sketch_text.splitlines() if ln.strip()]
    sections_html: list[str] = []

    for ln in raw_lines:
        blocks = re.findall(r"\[([^\]]+)\]", ln)
        if not blocks:
            blocks = [ln]
        if len(blocks) == 1:
            label = blocks[0].strip()
            tag = "header" if "nav" in label.lower() or "header" in label.lower() else ("footer" if "foot" in label.lower() else "section")
            sections_html.append(f'  <{tag} class="wb-band"><h2>{label}</h2></{tag}>')
        else:
            cols = "\n".join(f'    <div class="wb-card"><h3>{b.strip()}</h3></div>' for b in blocks)
            sections_html.append(f'  <section class="wb-grid">\n{cols}\n  </section>')

    html = (
        f"<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
        f'  <meta charset="UTF-8" />\n  <meta name="viewport" content="width=device-width, initial-scale=1.0" />\n'
        f"  <title>{title}</title>\n  <link rel=\"stylesheet\" href=\"styles.css\" />\n</head>\n<body>\n"
        + "\n".join(sections_html)
        + "\n</body>\n</html>\n"
    )
    css = (
        "* { box-sizing: border-box; }\n"
        "body { margin: 0; font-family: 'Segoe UI', sans-serif; background: #040812; color: #eaf4ff; padding: 16px; display: grid; gap: 14px; }\n"
        ".wb-band { background: #0b1830; border: 1px solid #2ea8ff; border-radius: 10px; padding: 22px; text-align: center; }\n"
        ".wb-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }\n"
        ".wb-card { background: #0b1830; border: 1px dashed #2ea8ff; border-radius: 10px; padding: 24px; text-align: center; }\n"
    )
    return {
        "success": True,
        "blocks_parsed": len(sections_html),
        "html": html,
        "css": css,
    }
