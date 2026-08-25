"""
Action Layer (PRD section 34-35).

Modality modules never touch the OS directly. They emit InputEvents, which
the ActionController translates into PyAutoGUI/Pynput calls. This keeps the
architecture clean and makes the controller trivially mockable in tests.

Safety behaviors implemented here (PRD section 42):
  - Global action cooldown (prevents runaway repeated actions)
  - Low-confidence rejection
  - Emergency stop flag
"""

from time import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from config.settings import SETTINGS
from models.events import ActionType, InputEvent, Modality

try:
    import pyautogui
    _HAS_PYAUTOGUI = True
except Exception:  # pragma: no cover - environment without display/pyautogui
    pyautogui = None
    _HAS_PYAUTOGUI = False


class ActionController:
    def __init__(self, settings=SETTINGS, backend=None, min_confidence: float = 50.0,
                 on_action: Optional[Callable[[InputEvent], None]] = None):
        """
        backend: an object exposing the pyautogui-like API. Defaults to the
        real `pyautogui` module if available, otherwise a no-op stub.
        Tests should inject a Mock/stub backend explicitly.
        """
        self.settings = settings
        self.backend = backend if backend is not None else (pyautogui if _HAS_PYAUTOGUI else _NullBackend())
        self.min_confidence = min_confidence
        self.on_action = on_action
        self._stopped = False
        self._last_action_time = float("-inf")
        self._dragging = False

    def stop(self):
        """Emergency stop: disable all further actions until resumed."""
        self._stopped = True

    def resume(self):
        self._stopped = False

    def is_stopped(self) -> bool:
        return self._stopped

    def _cooldown_ok(self, now: float) -> bool:
        return (now - self._last_action_time) >= self.settings.ACTION_COOLDOWN

    def execute(self, event: InputEvent, now: Optional[float] = None,
                min_confidence: Optional[float] = None) -> bool:
        """Attempt to execute an InputEvent. Returns True if executed."""
        now = now if now is not None else time()
        confidence_threshold = self.min_confidence if min_confidence is None else min_confidence

        if self._stopped:
            return False
        if event.confidence < confidence_threshold:
            return False
        # DRAG_END / PAUSE are exempt from cooldown so a drag can be released promptly.
        if event.action not in (
            ActionType.DRAG_END, ActionType.PAUSE_GESTURE, ActionType.MOVE_MOUSE,
            ActionType.SCROLL_UP, ActionType.SCROLL_DOWN,
        ) and not self._cooldown_ok(now):
            return False

        handler = self._handlers().get(event.action)
        if handler is None:
            return False

        try:
            handler(event)
        except Exception as error:
            if pyautogui is not None and isinstance(error, pyautogui.FailSafeException):
                self._stopped = True
                return False
            raise
        if event.action != ActionType.MOVE_MOUSE:
            self._last_action_time = now
        if self.on_action and event.action != ActionType.MOVE_MOUSE:
            self.on_action(event)
        return True

    def _handlers(self):
        b = self.backend
        return {
            ActionType.CLICK: lambda e: self._click(e),
            ActionType.DOUBLE_CLICK: lambda e: self._double_click(e),
            ActionType.RIGHT_CLICK: lambda e: self._right_click(e),
            ActionType.SCREENSHOT: lambda e: self._screenshot(),
            ActionType.MOVE_MOUSE: lambda e: b.moveTo(*self._xy(e)) if self._xy(e) else None,
            ActionType.SCROLL_UP: lambda e: self._scroll(e),
            ActionType.SCROLL_DOWN: lambda e: self._scroll(e),
            ActionType.DRAG_START: lambda e: self._drag_start(),
            ActionType.DRAG_END: lambda e: self._drag_end(),
            ActionType.BACK: lambda e: b.hotkey("alt", "left"),
            ActionType.FORWARD: lambda e: b.hotkey("alt", "right"),
            ActionType.OPEN_BROWSER: lambda e: self._open_browser(),
            ActionType.OPEN_YOUTUBE: lambda e: self._open_youtube(),
            ActionType.OPEN_CALCULATOR: lambda e: self._open_calculator(),
            ActionType.COPY: lambda e: b.hotkey("ctrl", "c"),
            ActionType.PASTE: lambda e: b.hotkey("ctrl", "v"),
            ActionType.SELECT_ALL: lambda e: b.hotkey("ctrl", "a"),
            ActionType.PAUSE_GESTURE: lambda e: None,
        }

    def _xy(self, event: InputEvent):
        if event.parameters and "x" in event.parameters and "y" in event.parameters:
            return event.parameters["x"], event.parameters["y"]
        return None

    def _scroll(self, event: InputEvent):
        amount = (self.settings.VOICE_SCROLL_AMOUNT
                  if event.modality == Modality.VOICE else self.settings.SCROLL_AMOUNT)
        if event.action == ActionType.SCROLL_DOWN:
            amount = -amount
        self.backend.scroll(amount)

    def _click(self, event: InputEvent):
        xy = self._xy(event)
        if xy:
            self.backend.click(*xy)
        else:
            self.backend.click()

    def _double_click(self, event: InputEvent):
        xy = self._xy(event)
        if xy:
            self.backend.doubleClick(*xy)
        else:
            self.backend.doubleClick()

    def _right_click(self, event: InputEvent):
        xy = self._xy(event)
        if xy:
            self.backend.rightClick(*xy)
        else:
            self.backend.rightClick()

    def _drag_start(self):
        if not self._dragging:
            self.backend.mouseDown()
            self._dragging = True

    def _drag_end(self):
        if self._dragging:
            self.backend.mouseUp()
            self._dragging = False

    def _open_browser(self):
        import webbrowser
        webbrowser.open("https://www.google.com")

    def _open_youtube(self):
        import webbrowser
        webbrowser.open("https://www.youtube.com")

    def _open_calculator(self):
        import subprocess
        try:
            subprocess.Popen(["calc.exe"])
        except FileNotFoundError:
            pass  # non-Windows dev environment; safe no-op

    def _screenshot(self):
        screenshot = getattr(self.backend, "screenshot", None)
        if screenshot is None:
            return
        output_dir = Path(__file__).resolve().parents[1] / "screenshots"
        output_dir.mkdir(exist_ok=True)
        filename = datetime.now().strftime("screenshot_%Y%m%d_%H%M%S_%f.png")
        screenshot().save(str(output_dir / filename))


class _NullBackend:
    """Fallback backend used when pyautogui isn't importable (e.g. headless
    Linux dev/test environments without a display)."""

    def click(self, *a, **k): pass
    def doubleClick(self, *a, **k): pass
    def rightClick(self, *a, **k): pass
    def moveTo(self, *a, **k): pass
    def scroll(self, *a, **k): pass
    def mouseDown(self, *a, **k): pass
    def mouseUp(self, *a, **k): pass
    def hotkey(self, *a, **k): pass
