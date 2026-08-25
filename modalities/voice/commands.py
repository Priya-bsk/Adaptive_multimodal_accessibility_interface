"""
Voice command vocabulary and parsing (PRD section 22-23).

Pure text-in / ActionType-out logic, independent of Whisper, so it can be
unit tested directly (see tests/test_commands.py).
"""
import re
from typing import Optional

from models.events import ActionType

# Ordered so more specific phrases are checked before shorter substrings.
COMMAND_MAP = [
    (r"\bdouble\s*click\b", ActionType.DOUBLE_CLICK),
    (r"\bright\s*click\b", ActionType.RIGHT_CLICK),
    (r"\bclick\b", ActionType.CLICK),
    (r"\bscroll\s*up\b|\bup\b", ActionType.SCROLL_UP),
    (r"\bscroll\s*down\b|\bdown\b", ActionType.SCROLL_DOWN),
    (r"\bpause\b|\bstop\b|\bpause\s*gesture\b", ActionType.PAUSE_GESTURE),
    (r"\bgo\s*back\b|\bback\b", ActionType.BACK),
    (r"\bgo\s*forward\b|\bforward\b", ActionType.FORWARD),
    (r"\byoutube\b", ActionType.OPEN_YOUTUBE),
    (r"\bopen\s*(?:the\s+)?browser\b|\bbrowser\b|\bchrome\b", ActionType.OPEN_BROWSER),
    (r"\bopen\s*(?:the\s+)?calculator\b|\bcalculator\b", ActionType.OPEN_CALCULATOR),
    (r"\bselect\s*all\b", ActionType.SELECT_ALL),
    (r"\bcopy\b", ActionType.COPY),
    (r"\bpaste\b", ActionType.PASTE),
]


def normalize(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[^a-z\s]", " ", text.lower())
    text = re.sub(
        r"\b(?:please|can|could|would|you|kindly|uh|um|hey|now|the|a|an)\b",
        " ",
        text,
    )
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_command(text: str) -> Optional[ActionType]:
    """Return the matching ActionType for recognized text, or None if the
    utterance doesn't match the supported command vocabulary."""
    if not text:
        return None
    normalized = normalize(text)
    for pattern, action in COMMAND_MAP:
        if re.search(pattern, normalized):
            return action
    return None


SUPPORTED_PHRASES = [
    "click",
    "double click",
    "right click",
    "scroll up",
    "scroll down",
    "up",
    "down",
    "pause",
    "stop",
    "pause gesture",
    "go back",
    "back",
    "go forward",
    "forward",
    "open browser",
    "browser",
    "chrome",
    "youtube",
    "open calculator",
    "calculator",
    "copy",
    "paste",
    "select all",
]
