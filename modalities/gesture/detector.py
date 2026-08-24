"""
Hand landmark detection using MediaPipe Hands (PRD section 17).

This module is hardware/library dependent (OpenCV + MediaPipe + a camera).
It is intentionally isolated from gestures.py (pure logic) and reliability.py
so those can be unit tested without a camera.
"""

from typing import Optional

from modalities.gesture.gestures import GestureRecognizer, GestureType
from modalities.gesture.reliability import GestureReliabilityInputs, compute_gesture_reliability

try:
    import cv2
    import mediapipe as mp
    _HAS_CV = True
except Exception:  # pragma: no cover
    cv2 = None
    mp = None
    _HAS_CV = False


class HandDetector:
    """Wraps MediaPipe Hands and produces per-frame gesture + reliability results."""

    # Landmark indices per MediaPipe Hands topology
    THUMB_TIP = 4
    INDEX_TIP = 8
    MIDDLE_TIP = 12
    RING_TIP = 16
    PINKY_TIP = 20
    WRIST = 0

    def __init__(self, max_num_hands: int = 1, min_detection_confidence: float = 0.6,
                 min_tracking_confidence: float = 0.5):
        if not _HAS_CV:
            raise RuntimeError(
                "OpenCV/MediaPipe are not available in this environment. "
                "Install opencv-python and mediapipe to use the gesture module."
            )
        self._mp_hands = mp.solutions.hands
        self._hands = self._mp_hands.Hands(
            max_num_hands=max_num_hands,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._mp_drawing = mp.solutions.drawing_utils
        self.recognizer = GestureRecognizer()
        self._last_landmarks = None

    def close(self):
        self._hands.close()

    def process(self, bgr_frame, lighting_score: float = 100.0):
        """Process one BGR frame. Returns (annotated_frame, gesture, reliability)."""
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        results = self._hands.process(rgb)
        h, w = bgr_frame.shape[:2]

        annotated = bgr_frame
        gesture = GestureType.NONE
        reliability = 0.0
        cursor_position = None

        if results.multi_hand_landmarks:
            hand_landmarks = results.multi_hand_landmarks[0]
            self._mp_drawing.draw_landmarks(annotated, hand_landmarks, self._mp_hands.HAND_CONNECTIONS)

            pts = [(lm.x * w, lm.y * h) for lm in hand_landmarks.landmark]
            thumb_tip = pts[self.THUMB_TIP]
            index_tip = pts[self.INDEX_TIP]
            finger_tips = [pts[self.INDEX_TIP], pts[self.MIDDLE_TIP], pts[self.RING_TIP], pts[self.PINKY_TIP]]
            palm_center = pts[self.WRIST]

            gesture = self.recognizer.process_frame(thumb_tip, index_tip, finger_tips, palm_center)
            if gesture == GestureType.INDEX_POINT:
                cursor_position = (index_tip[0] / w, index_tip[1] / h)

            stability = self._stability(pts)
            reliability = compute_gesture_reliability(GestureReliabilityInputs(
                hand_detected=True,
                landmark_visibility=1.0,  # all 21 landmarks returned when a hand is detected
                landmark_stability=stability,
                lighting_score=lighting_score,
            ))
            self._last_landmarks = pts
        else:
            reliability = compute_gesture_reliability(GestureReliabilityInputs(
                hand_detected=False, landmark_visibility=0.0, landmark_stability=0.0,
                lighting_score=lighting_score,
            ))
            self._last_landmarks = None

        return annotated, gesture, reliability, cursor_position

    def _stability(self, current_pts) -> float:
        """Rough stability metric: inverse of average landmark displacement
        since the previous frame, normalized to 0-1."""
        if self._last_landmarks is None or len(self._last_landmarks) != len(current_pts):
            return 1.0
        diffs = [
            ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
            for a, b in zip(current_pts, self._last_landmarks)
        ]
        avg_diff = sum(diffs) / len(diffs)
        # 0px movement -> stability 1.0; >=40px average jitter -> stability ~0
        return max(0.0, 1.0 - min(1.0, avg_diff / 40.0))
