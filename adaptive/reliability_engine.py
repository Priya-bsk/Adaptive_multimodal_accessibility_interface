"""
Reliability Engine.

Collects raw, modality-specific signals and normalizes them into a single
0-100 reliability score per modality. Individual modality reliability
formulas live alongside their modules (modalities/*/reliability.py); this
engine is just the aggregation point the rest of the app talks to.
"""

from dataclasses import dataclass
from models.events import ReliabilitySnapshot


def clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


@dataclass
class ReliabilityEngine:
    gesture: float = 0.0
    voice: float = 0.0
    gaze: float = 0.0

    def update(self, gesture: float = None, voice: float = None, gaze: float = None) -> ReliabilitySnapshot:
        if gesture is not None:
            self.gesture = clamp(gesture)
        if voice is not None:
            self.voice = clamp(voice)
        if gaze is not None:
            self.gaze = clamp(gaze)
        return self.snapshot()

    def snapshot(self) -> ReliabilitySnapshot:
        return ReliabilitySnapshot(gesture=self.gesture, voice=self.voice, gaze=self.gaze)

    @staticmethod
    def label_for(score: float) -> str:
        if score >= 75:
            return "Good"
        if score >= 50:
            return "Moderate"
        return "Poor"
