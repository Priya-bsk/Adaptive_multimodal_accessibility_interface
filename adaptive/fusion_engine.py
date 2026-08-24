"""
Fusion Engine (PRD section 32).

MVP fusion pattern: "Voice provides the action; gaze provides the target."
Fusion only activates when both voice and gaze reliability are >= FUSION_THRESHOLD,
and the voice command is one that's compatible with a gaze target (currently: click,
double click, right click).
"""

from dataclasses import dataclass
from typing import Optional, Tuple

from config.settings import SETTINGS
from models.events import ActionType, InputEvent, Modality

FUSION_COMPATIBLE_ACTIONS = {
    ActionType.CLICK,
    ActionType.DOUBLE_CLICK,
    ActionType.RIGHT_CLICK,
}


@dataclass
class FusionEngine:
    settings = SETTINGS

    def is_available(self, voice_reliability: float, gaze_reliability: float) -> bool:
        return (voice_reliability >= self.settings.FUSION_THRESHOLD and
                gaze_reliability >= self.settings.FUSION_THRESHOLD)

    def try_fuse(self, voice_action: Optional[ActionType], voice_confidence: float,
                 gaze_target: Optional[Tuple[int, int]], voice_reliability: float,
                 gaze_reliability: float) -> Optional[InputEvent]:
        """Return a fused InputEvent if conditions are satisfied, else None."""
        if voice_action is None or gaze_target is None:
            return None
        if not self.is_available(voice_reliability, gaze_reliability):
            return None
        if voice_action not in FUSION_COMPATIBLE_ACTIONS:
            return None

        confidence = min(voice_reliability, gaze_reliability, voice_confidence)
        return InputEvent(
            modality=Modality.FUSION,
            action=voice_action,
            confidence=confidence,
            parameters={"x": gaze_target[0], "y": gaze_target[1]},
        )
