from modalities.voice.commands import parse_command
from models.events import ActionType


def test_scroll_down():
    assert parse_command("scroll down") == ActionType.SCROLL_DOWN


def test_scroll_up():
    assert parse_command("please scroll up now") == ActionType.SCROLL_UP


def test_double_click_before_click():
    assert parse_command("double click") == ActionType.DOUBLE_CLICK


def test_right_click_before_click():
    assert parse_command("right click") == ActionType.RIGHT_CLICK


def test_plain_click():
    assert parse_command("click") == ActionType.CLICK


def test_open_browser():
    assert parse_command("open browser") == ActionType.OPEN_BROWSER


def test_open_calculator():
    assert parse_command("open calculator") == ActionType.OPEN_CALCULATOR


def test_navigation():
    assert parse_command("go back") == ActionType.BACK
    assert parse_command("go forward") == ActionType.FORWARD


def test_keyboard_commands():
    assert parse_command("copy") == ActionType.COPY
    assert parse_command("paste") == ActionType.PASTE
    assert parse_command("select all") == ActionType.SELECT_ALL


def test_unsupported_utterance_returns_none():
    assert parse_command("what's the weather today") is None


def test_empty_text_returns_none():
    assert parse_command("") is None
    assert parse_command(None) is None
