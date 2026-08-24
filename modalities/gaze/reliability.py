"""
Gaze reliability scoring (PRD section 26).

Simple weighted combination of face visibility, eye visibility, and gaze
point stability -- no advanced eye-tracking confidence model required.
"""

from dataclasses import dataclass


@dataclass
class GazeReliabilityInputs:
    face_detected: bool
    eyes_detected: bool
    eye_landmark_visibility: float  # 0-1
    gaze_stability: float           # 0-1, inverse of jitter in estimated gaze point


def compute_gaze_reliability(inputs: GazeReliabilityInputs) -> float:
    if not inputs.face_detected or not inputs.eyes_detected:
        return 0.0

    visibility_component = inputs.eye_landmark_visibility * 100.0
    stability_component = inputs.gaze_stability * 100.0

    score = visibility_component * 0.55 + stability_component * 0.45
    return max(0.0, min(100.0, score))
