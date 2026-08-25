"""
Shared, library-agnostic data structures used across the application.

Keeping these independent of MediaPipe / Whisper / PyAutoGUI types is what
lets the Adaptive Engine and Action Controller stay decoupled from any one
recognition library (see PRD section 36).
"""

from dataclasses import dataclass, field
from enum import Enum
from time import time
from typing import Optional, Dict, Any


class Modality(str, Enum):
    GESTURE = "GESTURE"
    VOICE = "VOICE"
    GAZE = "GAZE"
    FUSION = "FUSION"
    NONE = "NONE"


class ActionType(str, Enum):
    CLICK = "CLICK"
    DOUBLE_CLICK = "DOUBLE_CLICK"
    RIGHT_CLICK = "RIGHT_CLICK"
    SCREENSHOT = "SCREENSHOT"
    MOVE_MOUSE = "MOVE_MOUSE"
    SCROLL_UP = "SCROLL_UP"
    SCROLL_DOWN = "SCROLL_DOWN"
    DRAG_START = "DRAG_START"
    DRAG_END = "DRAG_END"
    BACK = "BACK"
    FORWARD = "FORWARD"
    OPEN_BROWSER = "OPEN_BROWSER"
    OPEN_YOUTUBE = "OPEN_YOUTUBE"
    OPEN_CALCULATOR = "OPEN_CALCULATOR"
    COPY = "COPY"
    PASTE = "PASTE"
    SELECT_ALL = "SELECT_ALL"
    PAUSE_GESTURE = "PAUSE_GESTURE"


class AppState(str, Enum):
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    ERROR = "ERROR"


@dataclass
class InputEvent:
    """A single recognized input from any modality."""
    modality: Modality
    action: ActionType
    confidence: float  # 0-100
    timestamp: float = field(default_factory=time)
    parameters: Optional[Dict[str, Any]] = None


@dataclass
class ReliabilitySnapshot:
    gesture: float
    voice: float
    gaze: float
    timestamp: float = field(default_factory=time)


@dataclass
class DecisionResult:
    selected_modality: Modality
    decision_reason: str
    reliabilities: ReliabilitySnapshot
    is_fusion: bool = False


@dataclass
class LogRecordDecision:
    timestamp: float
    gesture_score: float
    voice_score: float
    gaze_score: float
    current_mode: str
    selected_mode: str
    decision_reason: str


@dataclass
class LogRecordAction:
    timestamp: float
    modality: str
    command: str
    action: str
    confidence: float
