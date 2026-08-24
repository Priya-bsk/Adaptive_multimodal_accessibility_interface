from adaptive.fusion_engine import FusionEngine
from models.events import ActionType, Modality


def test_fusion_click_with_gaze_target():
    engine = FusionEngine()
    event = engine.try_fuse(
        voice_action=ActionType.CLICK, voice_confidence=90,
        gaze_target=(500, 300), voice_reliability=89, gaze_reliability=86,
    )
    assert event is not None
    assert event.modality == Modality.FUSION
    assert event.action == ActionType.CLICK
    assert event.parameters == {"x": 500, "y": 300}


def test_fusion_blocked_when_voice_reliability_too_low():
    engine = FusionEngine()
    event = engine.try_fuse(
        voice_action=ActionType.CLICK, voice_confidence=90,
        gaze_target=(500, 300), voice_reliability=60, gaze_reliability=90,
    )
    assert event is None


def test_fusion_blocked_when_gaze_reliability_too_low():
    engine = FusionEngine()
    event = engine.try_fuse(
        voice_action=ActionType.CLICK, voice_confidence=90,
        gaze_target=(500, 300), voice_reliability=90, gaze_reliability=60,
    )
    assert event is None


def test_fusion_blocked_for_incompatible_action():
    engine = FusionEngine()
    event = engine.try_fuse(
        voice_action=ActionType.SCROLL_DOWN, voice_confidence=90,
        gaze_target=(500, 300), voice_reliability=90, gaze_reliability=90,
    )
    assert event is None


def test_fusion_blocked_without_gaze_target():
    engine = FusionEngine()
    event = engine.try_fuse(
        voice_action=ActionType.CLICK, voice_confidence=90,
        gaze_target=None, voice_reliability=90, gaze_reliability=90,
    )
    assert event is None
