"""
Central configuration for the Adaptive Multimodal Accessibility Interface.

Per the PRD, all thresholds and tunable values live here so nothing is
hard-coded throughout the application.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # ---- Reliability thresholds (0-100 scale) ----
    GESTURE_MIN_RELIABILITY: int = 50
    VOICE_MIN_RELIABILITY: int = 50
    MANUAL_VOICE_MIN_RELIABILITY: int = 20
    GAZE_MIN_RELIABILITY: int = 50

    GOOD_RELIABILITY: int = 75
    MODERATE_RELIABILITY: int = 50

    # ---- Adaptive decision engine ----
    SWITCH_MARGIN: int = 10                # new modality must beat current by this much
    STAY_THRESHOLD: int = 60               # stay on current modality if it remains above this
    SWITCH_CONFIRMATION_TIME: float = 0.75  # seconds a modality must sustain lead before switching

    # ---- Fusion ----
    FUSION_THRESHOLD: int = 75             # both voice & gaze must be >= this to fuse

    # ---- Safety / debouncing ----
    ACTION_COOLDOWN: float = 0.6           # seconds between any two executed actions
    GESTURE_DEBOUNCE: float = 0.5          # seconds between discrete gesture triggers
    SCROLL_INTERVAL: float = 0.12          # seconds between continuous palm scroll ticks
    BLINK_DEBOUNCE: float = 0.4            # seconds between repeated blink clicks
    PINCH_THRESHOLD_PX: float = 40.0       # thumb-index pixel distance to count as a pinch
    SWIPE_MIN_DISTANCE_PX: float = 80.0    # minimum movement to count as a swipe

    # ---- Camera / audio ----
    CAMERA_INDEX: int = 0
    CAMERA_WIDTH: int = 640
    CAMERA_HEIGHT: int = 480
    CAMERA_FPS_TARGET: int = 24
    SCROLL_AMOUNT: int = 5
    VOICE_SCROLL_AMOUNT: int = 100
    GAZE_SMOOTHING: float = 0.15
    GAZE_DEADZONE_PX: int = 6
    CURSOR_SAFE_MARGIN: int = 8

    AUDIO_SAMPLE_RATE: int = 16000
    AUDIO_BLOCK_SECONDS: float = 1.5
    VOICE_SIGNAL_MIN_RMS: float = 0.0008
    AUDIO_NOISE_FLOOR_RMS: float = 0.0008
    AUDIO_NOISE_CEILING_RMS: float = 0.02

    # ---- Whisper ----
    WHISPER_MODEL_SIZE: str = "base"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    # ---- Logging ----
    LOG_DIR: str = "logs"
    LOG_FILE: str = "events.jsonl"
    MAX_RECENT_EVENTS: int = 50

    # ---- UI ----
    UI_REFRESH_MS: int = 33  # ~30 FPS UI tick
    WINDOW_MIN_WIDTH: int = 1280
    WINDOW_MIN_HEIGHT: int = 800


SETTINGS = Settings()
