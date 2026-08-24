"""
Context Analyzer (PRD section 12).

Produces simple GOOD / MEDIUM / POOR labels for lighting, noise, and
visibility. Intentionally simple per the PRD -- no sophisticated
environmental classification is required for the MVP.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np


def _label(score: float) -> str:
    if score >= 70:
        return "GOOD"
    if score >= 40:
        return "MEDIUM"
    return "POOR"


@dataclass
class EnvironmentState:
    lighting_score: float = 0.0
    noise_score: float = 0.0          # higher = more noise
    face_visibility: float = 0.0
    hand_visibility: float = 0.0
    eye_visibility: float = 0.0

    @property
    def lighting_label(self) -> str:
        return _label(self.lighting_score)

    @property
    def noise_label(self) -> str:
        # Noise is inverted: low noise score = GOOD
        return _label(100 - self.noise_score)

    @property
    def face_visibility_label(self) -> str:
        return _label(self.face_visibility)

    @property
    def hand_visibility_label(self) -> str:
        return _label(self.hand_visibility)

    @property
    def eye_visibility_label(self) -> str:
        return _label(self.eye_visibility)


class ContextAnalyzer:
    """Derives simple environment metrics from a camera frame and audio level."""

    def estimate_lighting(self, frame: Optional[np.ndarray]) -> float:
        """Return 0-100 brightness score from mean pixel intensity."""
        if frame is None:
            return 0.0
        try:
            mean_intensity = float(np.mean(frame))
            # Typical well-lit indoor frame ~ 90-180 mean intensity (0-255 scale)
            score = (mean_intensity / 255.0) * 100.0
            return max(0.0, min(100.0, score))
        except Exception:
            return 0.0

    def estimate_noise(self, audio_rms: Optional[float], noise_floor: float = 0.02) -> float:
        """Return a 0-100 'amount of noise' score from an RMS audio level."""
        if audio_rms is None:
            return 0.0
        excess = max(0.0, audio_rms - noise_floor)
        score = min(100.0, excess * 800.0)
        return score

    def visibility_from_landmarks(self, landmarks_detected: bool, landmark_count: int,
                                   expected_count: int) -> float:
        if not landmarks_detected or expected_count == 0:
            return 0.0
        ratio = min(1.0, landmark_count / expected_count)
        return ratio * 100.0

    def build_state(self, frame=None, audio_rms=None, face_detected=False, face_landmark_ratio=0.0,
                     hand_detected=False, hand_landmark_ratio=0.0, eyes_detected=False,
                     eye_landmark_ratio=0.0) -> EnvironmentState:
        return EnvironmentState(
            lighting_score=self.estimate_lighting(frame),
            noise_score=self.estimate_noise(audio_rms),
            face_visibility=face_landmark_ratio * 100.0 if face_detected else 0.0,
            hand_visibility=hand_landmark_ratio * 100.0 if hand_detected else 0.0,
            eye_visibility=eye_landmark_ratio * 100.0 if eyes_detected else 0.0,
        )
