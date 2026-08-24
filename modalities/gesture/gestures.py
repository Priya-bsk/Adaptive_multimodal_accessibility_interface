"""
Gesture interpretation logic (PRD sections 17-21).

This module is pure logic: given hand landmark positions (as simple (x, y)
tuples in pixel space, already extracted from MediaPipe by detector.py), it
determines which gesture, if any, occurred. Kept independent of MediaPipe
types so it can be unit tested with plain tuples.
"""

from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from time import time
from typing import Deque, Optional, Tuple

from config.settings import SETTINGS

Point = Tuple[float, float]


class GestureType(str, Enum):
    NONE = "NONE"
    INDEX_POINT = "INDEX_POINT"
    V_SHAPE = "V_SHAPE"
    PINCH = "PINCH"
    DOUBLE_PINCH = "DOUBLE_PINCH"
    SWIPE_UP = "SWIPE_UP"
    SWIPE_DOWN = "SWIPE_DOWN"
    FIST = "FIST"
    OPEN_PALM = "OPEN_PALM"


def distance(a: Point, b: Point) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def is_pinch(thumb_tip: Point, index_tip: Point, threshold_px: float = SETTINGS.PINCH_THRESHOLD_PX) -> bool:
    return distance(thumb_tip, index_tip) < threshold_px


def is_fist(finger_tips: list, palm_center: Point, closed_radius_px: float = 55.0) -> bool:
    """A fist is when all fingertips are close to the palm center."""
    if not finger_tips:
        return False
    return all(distance(tip, palm_center) < closed_radius_px for tip in finger_tips)


def is_open_palm(finger_tips: list, palm_center: Point, open_radius_px: float = 90.0) -> bool:
    if not finger_tips:
        return False
    return all(distance(tip, palm_center) > open_radius_px for tip in finger_tips)


def is_index_point(index_tip: Point, other_finger_tips: list, palm_center: Point,
                   extended_radius_px: float = 90.0, closed_radius_px: float = 75.0) -> bool:
    """Return true when the index finger is extended and the others are folded."""
    return (
        distance(index_tip, palm_center) > extended_radius_px
        and all(distance(tip, palm_center) < closed_radius_px for tip in other_finger_tips)
    )


def is_v_shape(index_tip: Point, middle_tip: Point, other_finger_tips: list,
               palm_center: Point, extended_radius_px: float = 90.0,
               closed_radius_px: float = 75.0, gap_px: float = 35.0) -> bool:
    """Return true when index and middle fingers form a separated V."""
    return (
        distance(index_tip, palm_center) > extended_radius_px
        and distance(middle_tip, palm_center) > extended_radius_px
        and distance(index_tip, middle_tip) > gap_px
        and all(distance(tip, palm_center) < closed_radius_px for tip in other_finger_tips)
    )


@dataclass
class GestureRecognizer:
    """Stateful recognizer that applies debouncing/cooldown (PRD section 17)."""

    history: Deque[Point] = field(default_factory=lambda: deque(maxlen=8))
    last_trigger_time: float = 0.0
    debounce_seconds: float = SETTINGS.GESTURE_DEBOUNCE
    swipe_min_distance: float = SETTINGS.SWIPE_MIN_DISTANCE_PX
    _neutral: bool = True  # tracks whether hand has returned to neutral since last pinch
    _fist_ready: bool = True
    _last_pinch_time: Optional[float] = None
    double_pinch_window: float = 0.9
    _open_palm_active: bool = False
    _last_scroll_point: Optional[Point] = None
    _last_scroll_time: float = 0.0

    def _cooldown_ok(self, now: float) -> bool:
        return (now - self.last_trigger_time) >= self.debounce_seconds

    def process_frame(self, thumb_tip: Optional[Point], index_tip: Optional[Point],
                       finger_tips: Optional[list], palm_center: Optional[Point],
                       now: Optional[float] = None) -> GestureType:
        now = now if now is not None else time()

        if palm_center is not None:
            self.history.append(palm_center)

        # Full-palm movement: emit slow, repeated scroll ticks while moving.
        if finger_tips and palm_center and is_open_palm(finger_tips, palm_center):
            if self._last_scroll_point is not None:
                dy = palm_center[1] - self._last_scroll_point[1]
                if abs(dy) >= 2.0 and now - self._last_scroll_time >= SETTINGS.SCROLL_INTERVAL:
                    self._last_scroll_time = now
                    self._open_palm_active = True
                    self._last_scroll_point = palm_center
                    return GestureType.SWIPE_UP if dy < 0 else GestureType.SWIPE_DOWN
            self._last_scroll_point = palm_center
            if not self._open_palm_active:
                self.last_trigger_time = now
                self._neutral = True
                self._fist_ready = True
                self._open_palm_active = True
                return GestureType.OPEN_PALM
            return GestureType.NONE
        self._open_palm_active = False
        self._last_scroll_point = None
        self._last_scroll_time = 0.0

        # Fist: pause, once per closed-hand pose.
        if finger_tips and palm_center and is_fist(finger_tips, palm_center):
            if self._fist_ready and self._cooldown_ok(now):
                self.last_trigger_time = now
                self._fist_ready = False
                return GestureType.FIST
            return GestureType.NONE
        self._fist_ready = True

        # V shape: screenshot, once per pose.
        if (finger_tips and palm_center and index_tip and len(finger_tips) >= 4
                and is_v_shape(index_tip, finger_tips[1], finger_tips[2:], palm_center)):
            if self._fist_ready and self._cooldown_ok(now):
                self.last_trigger_time = now
                self._fist_ready = False
                return GestureType.V_SHAPE
            return GestureType.NONE

        # Pinch: click. A second pinch within the window requests a double-click.
        if thumb_tip and index_tip and is_pinch(thumb_tip, index_tip):
            if self._neutral and self._cooldown_ok(now):
                self.last_trigger_time = now
                self._neutral = False
                if self._last_pinch_time is not None and now - self._last_pinch_time <= self.double_pinch_window:
                    self._last_pinch_time = None
                    return GestureType.DOUBLE_PINCH
                self._last_pinch_time = now
                return GestureType.PINCH
            return GestureType.NONE
        else:
            self._neutral = True

        if (finger_tips and palm_center and index_tip
            and is_index_point(index_tip, finger_tips[1:], palm_center)):
            return GestureType.INDEX_POINT

        # Swipe: compare oldest vs newest tracked palm position
        if len(self.history) >= self.history.maxlen:
            dy = self.history[-1][1] - self.history[0][1]
            if abs(dy) >= self.swipe_min_distance and self._cooldown_ok(now):
                self.last_trigger_time = now
                self.history.clear()
                return GestureType.SWIPE_UP if dy < 0 else GestureType.SWIPE_DOWN

        return GestureType.NONE


GESTURE_TO_ACTION = {
    GestureType.PINCH: "CLICK",
    GestureType.DOUBLE_PINCH: "DOUBLE_CLICK",
    GestureType.SWIPE_UP: "SCROLL_UP",
    GestureType.SWIPE_DOWN: "SCROLL_DOWN",
    GestureType.FIST: "PAUSE_GESTURE",
    GestureType.V_SHAPE: "SCREENSHOT",
    GestureType.OPEN_PALM: "PAUSE_GESTURE",
}
