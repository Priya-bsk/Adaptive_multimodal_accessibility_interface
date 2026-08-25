"""
Eye-gaze tracking using MediaPipe Face Mesh (PRD section 25-26).

Hardware/library dependent. Produces an approximate gaze point and blink
state per frame. Pairs with calibration.py (pure logic) and reliability.py
(pure logic) which can both be unit tested independently.
"""

from collections import deque
from statistics import median
from time import time
from typing import Optional, Tuple

from config.settings import SETTINGS
from modalities.gaze.reliability import GazeReliabilityInputs, compute_gaze_reliability

try:
    import cv2
    import mediapipe as mp
    _HAS_CV = True
except Exception:  # pragma: no cover
    cv2 = None
    mp = None
    _HAS_CV = False

# MediaPipe Face Mesh landmark indices (subset used for approximate gaze/blink)
LEFT_EYE = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [362, 385, 387, 263, 373, 380]
LEFT_IRIS = [468, 469, 470, 471]
RIGHT_IRIS = [473, 474, 475, 476]


def _eye_aspect_ratio(eye_pts) -> float:
    """Standard EAR formula; low value => eye closed (blink)."""
    import math

    def dist(a, b):
        return math.hypot(a[0] - b[0], a[1] - b[1])

    vertical1 = dist(eye_pts[1], eye_pts[5])
    vertical2 = dist(eye_pts[2], eye_pts[4])
    horizontal = dist(eye_pts[0], eye_pts[3])
    if horizontal == 0:
        return 0.0
    return (vertical1 + vertical2) / (2.0 * horizontal)


def _normalized_iris_position(iris_pts, eye_pts) -> Tuple[float, float]:
    """Express iris position inside the eye so head movement is minimized."""
    iris_x = sum(point[0] for point in iris_pts) / len(iris_pts)
    iris_y = sum(point[1] for point in iris_pts) / len(iris_pts)
    eye_xs = [point[0] for point in eye_pts]
    eye_ys = [point[1] for point in eye_pts]
    width = max(1.0, max(eye_xs) - min(eye_xs))
    height = max(1.0, max(eye_ys) - min(eye_ys))
    return (
        max(0.0, min(1.0, (iris_x - min(eye_xs)) / width)),
        max(0.0, min(1.0, (iris_y - min(eye_ys)) / height)),
    )


class GazeTracker:
    BLINK_EAR_THRESHOLD = 0.19

    def __init__(self, min_detection_confidence: float = 0.6, min_tracking_confidence: float = 0.5):
        if not _HAS_CV:
            raise RuntimeError(
                "OpenCV/MediaPipe are not available in this environment. "
                "Install opencv-python and mediapipe to use the gaze module."
            )
        self._mp_face = mp.solutions.face_mesh
        self._face_mesh = self._mp_face.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,  # required for iris landmarks
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._history = deque(maxlen=6)
        self._gaze_filter = deque(maxlen=5)
        self._last_blink_time = 0.0
        self._eyes_closed_prev = False

    def close(self):
        self._face_mesh.close()

    def process(self, bgr_frame, now: Optional[float] = None):
        """Returns dict with keys: face_detected, eyes_detected, raw_gaze (x,y),
        blink (bool), reliability (float)."""
        now = now if now is not None else time()
        h, w = bgr_frame.shape[:2]
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        results = self._face_mesh.process(rgb)

        out = {
            "face_detected": False, "eyes_detected": False,
            "raw_gaze": None, "blink": False, "reliability": 0.0,
        }

        if not results.multi_face_landmarks:
            return out

        landmarks = results.multi_face_landmarks[0].landmark
        pts = [(lm.x * w, lm.y * h) for lm in landmarks]

        left_eye_pts = [pts[i] for i in LEFT_EYE]
        right_eye_pts = [pts[i] for i in RIGHT_EYE]
        left_iris_pts = [pts[i] for i in LEFT_IRIS] if len(pts) > max(LEFT_IRIS) else None
        right_iris_pts = [pts[i] for i in RIGHT_IRIS] if len(pts) > max(RIGHT_IRIS) else None

        out["face_detected"] = True
        out["eyes_detected"] = True

        # Normalize iris position within each eye to reduce head-position drift.
        if left_iris_pts and right_iris_pts:
            left_gaze = _normalized_iris_position(left_iris_pts, left_eye_pts)
            right_gaze = _normalized_iris_position(right_iris_pts, right_eye_pts)
            ix = (left_gaze[0] + right_gaze[0]) / 2.0
            iy = (left_gaze[1] + right_gaze[1]) / 2.0
        else:
            left_center = _normalized_iris_position(left_eye_pts, left_eye_pts)
            right_center = _normalized_iris_position(right_eye_pts, right_eye_pts)
            ix = (left_center[0] + right_center[0]) / 2.0
            iy = (left_center[1] + right_center[1]) / 2.0

        # Blink detection via eye aspect ratio
        ear = (_eye_aspect_ratio(left_eye_pts) + _eye_aspect_ratio(right_eye_pts)) / 2.0
        eyes_closed = ear < self.BLINK_EAR_THRESHOLD
        out["eyes_detected"] = not eyes_closed
        blink_edge = eyes_closed and not self._eyes_closed_prev
        self._eyes_closed_prev = eyes_closed

        if blink_edge and (now - self._last_blink_time) >= SETTINGS.BLINK_DEBOUNCE:
            out["blink"] = True
            self._last_blink_time = now

        if eyes_closed:
            self._gaze_filter.clear()
            self._history.clear()
            return out

        self._gaze_filter.append((ix, iy))
        filtered_x = median(point[0] for point in self._gaze_filter)
        filtered_y = median(point[1] for point in self._gaze_filter)
        out["raw_gaze"] = (filtered_x, filtered_y)
        self._history.append((filtered_x, filtered_y))

        stability = self._stability()
        out["reliability"] = compute_gaze_reliability(GazeReliabilityInputs(
            face_detected=True, eyes_detected=not eyes_closed,
            eye_landmark_visibility=1.0, gaze_stability=stability,
        ))
        return out

    def _stability(self) -> float:
        if len(self._history) < 2:
            return 1.0
        diffs = []
        pts = list(self._history)
        for a, b in zip(pts[1:], pts[:-1]):
            diffs.append(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)
        avg_diff = sum(diffs) / len(diffs)
        return max(0.0, 1.0 - min(1.0, avg_diff / 25.0))
