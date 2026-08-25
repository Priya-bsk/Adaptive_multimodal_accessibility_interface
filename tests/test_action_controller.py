from unittest.mock import MagicMock

from actions.controller import ActionController
from models.events import ActionType, InputEvent, Modality


def make_controller(min_confidence=50.0):
    backend = MagicMock()
    controller = ActionController(backend=backend, min_confidence=min_confidence)
    return controller, backend


def test_click_executes_on_backend():
    controller, backend = make_controller()
    event = InputEvent(modality=Modality.GESTURE, action=ActionType.CLICK, confidence=90)
    assert controller.execute(event, now=0.0) is True
    backend.click.assert_called_once()


def test_low_confidence_action_is_rejected():
    controller, backend = make_controller(min_confidence=50.0)
    event = InputEvent(modality=Modality.VOICE, action=ActionType.CLICK, confidence=20)
    assert controller.execute(event, now=0.0) is False
    backend.click.assert_not_called()


def test_manual_voice_threshold_override_allows_twenty_percent():
    controller, backend = make_controller(min_confidence=50.0)
    event = InputEvent(modality=Modality.VOICE, action=ActionType.CLICK, confidence=20)
    assert controller.execute(event, now=0.0, min_confidence=20.0) is True
    backend.click.assert_called_once()


def test_cooldown_blocks_rapid_repeats():
    controller, backend = make_controller()
    e1 = InputEvent(modality=Modality.GESTURE, action=ActionType.CLICK, confidence=90)
    e2 = InputEvent(modality=Modality.GESTURE, action=ActionType.CLICK, confidence=90)
    assert controller.execute(e1, now=0.0) is True
    assert controller.execute(e2, now=0.05) is False  # within cooldown
    assert controller.execute(e2, now=1.0) is True    # after cooldown


def test_emergency_stop_blocks_all_actions():
    controller, backend = make_controller()
    controller.stop()
    event = InputEvent(modality=Modality.GESTURE, action=ActionType.CLICK, confidence=90)
    assert controller.execute(event, now=0.0) is False
    backend.click.assert_not_called()

    controller.resume()
    assert controller.execute(event, now=0.0) is True


def test_click_with_target_coordinates():
    controller, backend = make_controller()
    event = InputEvent(modality=Modality.FUSION, action=ActionType.CLICK, confidence=90,
                        parameters={"x": 400, "y": 250})
    assert controller.execute(event, now=0.0) is True
    backend.click.assert_called_once_with(400, 250)


def test_mouse_move_is_not_blocked_by_action_cooldown():
    controller, backend = make_controller()
    move = InputEvent(modality=Modality.GESTURE, action=ActionType.MOVE_MOUSE, confidence=90,
                      parameters={"x": 100, "y": 200})
    assert controller.execute(move, now=0.0) is True
    assert controller.execute(move, now=0.01) is True
    assert backend.moveTo.call_count == 2


def test_screenshot_is_saved_by_backend():
    controller, backend = make_controller()
    screenshot = MagicMock()
    backend.screenshot.return_value = screenshot
    event = InputEvent(modality=Modality.GESTURE, action=ActionType.SCREENSHOT, confidence=90)
    assert controller.execute(event, now=0.0) is True
    screenshot.save.assert_called_once()


def test_scroll_sends_visible_wheel_tick():
    controller, backend = make_controller()
    up = InputEvent(modality=Modality.GESTURE, action=ActionType.SCROLL_UP, confidence=90)
    down = InputEvent(modality=Modality.GESTURE, action=ActionType.SCROLL_DOWN, confidence=90)
    assert controller.execute(up, now=0.0) is True
    assert controller.execute(down, now=1.0) is True
    backend.scroll.assert_any_call(5)
    backend.scroll.assert_any_call(-5)


def test_voice_scroll_uses_larger_scroll_amount():
    controller, backend = make_controller()
    up = InputEvent(modality=Modality.VOICE, action=ActionType.SCROLL_UP, confidence=90)
    down = InputEvent(modality=Modality.VOICE, action=ActionType.SCROLL_DOWN, confidence=90)
    assert controller.execute(up, now=0.0) is True
    assert controller.execute(down, now=1.0) is True
    backend.scroll.assert_any_call(100)
    backend.scroll.assert_any_call(-100)
