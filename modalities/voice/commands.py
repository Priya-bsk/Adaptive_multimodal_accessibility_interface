import re
from typing import Optional

from models.events import ActionType


COMMAND_MAP = [
    # Mouse
    (r"\bdouble\s*click\b", ActionType.DOUBLE_CLICK),
    (r"\bright\s*click\b", ActionType.RIGHT_CLICK),
    (r"\bclick\b", ActionType.CLICK),

    # Scrolling
    (r"\bscroll\s*up\b", ActionType.SCROLL_UP),
    (r"\bscroll\s*down\b", ActionType.SCROLL_DOWN),

    # Control
    (r"\bpause\b|\bstop\b|\bpause\s*gesture\b", ActionType.PAUSE_GESTURE),

    # Navigation
    (r"\bgo\s*back\b|\bback\b", ActionType.BACK),
    (r"\bgo\s*forward\b|\bforward\b", ActionType.FORWARD),

    # Applications
    (r"\bopen\s*browser\b|\bbrowser\b", ActionType.OPEN_BROWSER),
    (r"\bopen\s*calculator\b|\bcalculator\b", ActionType.OPEN_CALCULATOR),

    # Editing
    (r"\bselect\s*all\b", ActionType.SELECT_ALL),
    (r"\bcopy\b", ActionType.COPY),
    (r"\bpaste\b", ActionType.PASTE),
]


def normalize(text: str) -> str:
    return re.sub(r"[^a-z\s]", "", text.lower()).strip()


def parse_command(text: str) -> Optional[ActionType]:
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
    "pause",
    "stop",
    "pause gesture",
    "go back",
    "back",
    "go forward",
    "forward",
    "open browser",
    "browser",
    "open calculator",
    "calculator",
    "copy",
    "paste",
    "select all",
]