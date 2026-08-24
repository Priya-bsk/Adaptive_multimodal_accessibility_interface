"""
Gesture reliability scoring (PRD section 13, informed by section 26's style).

Combines hand visibility, landmark stability, and lighting into a single
0-100 reliability score. Simple weighted sum -- no ML model.
"""

from dataclasses import dataclass


@dataclass
class GestureReliabilityInputs:
    hand_detected: bool
    landmark_visibility: float  # 0-1, fraction of expected landmarks visible/confident
    landmark_stability: float   # 0-1, inverse of jitter between frames
    lighting_score: float       # 0-100


def compute_gesture_reliability(inputs: GestureReliabilityInputs) -> float:
    if not inputs.hand_detected:
        return 0.0

    visibility_component = inputs.landmark_visibility * 100.0
    stability_component = inputs.landmark_stability * 100.0
    lighting_component = inputs.lighting_score

    score = (
        visibility_component * 0.5 +
        stability_component * 0.35 +
        lighting_component * 0.15
    )
    return max(0.0, min(100.0, score))
