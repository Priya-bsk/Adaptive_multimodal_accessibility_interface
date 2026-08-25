from context.analyzer import ContextAnalyzer
from modalities.voice.commands import parse_command
from modalities.voice.recognizer import is_voice_signal_sufficient
from modalities.voice.reliability import VoiceReliabilityInputs, VoiceReliabilityTracker
from models.events import ActionType, Modality, AppState
from ui.main_window import MainWindow


def test_voice_command_match_stays_above_execution_threshold():
    tracker = VoiceReliabilityTracker()
    score = tracker.compute(VoiceReliabilityInputs(
        audio_level_ok=True,
        noise_score=0.0,
        command_matched=True,
        whisper_avg_logprob=-0.2,
    ))
    assert score >= 50.0


def test_valid_command_remains_actionable_under_heavier_noise():
    tracker = VoiceReliabilityTracker()
    score = tracker.compute(VoiceReliabilityInputs(
        audio_level_ok=True,
        noise_score=100.0,
        command_matched=True,
        whisper_avg_logprob=-0.8,
    ))
    assert score >= 50.0


def test_ambient_noise_and_speech_signal_are_measured_separately():
    analyzer = ContextAnalyzer()
    voice_rms = 0.03
    noise_score = analyzer.estimate_noise(voice_rms)
    signal_score = analyzer.estimate_signal_level(voice_rms)
    assert noise_score >= 0.0 and signal_score >= 0.0
    assert 0.0 < signal_score < 100.0
    assert noise_score <= 100.0


def test_background_noise_uses_realistic_rms_range():
    analyzer = ContextAnalyzer()
    assert analyzer.estimate_noise(0.0008) == 0.0
    assert 0.0 < analyzer.estimate_noise(0.005) < 50.0
    assert analyzer.estimate_noise(0.02) == 100.0


def test_voice_recognition_uses_current_rms_for_confidence():
    window = MainWindow.__new__(MainWindow)
    window.app_state = AppState.ACTIVE
    window.manual_mode = Modality.NONE
    window.decision_engine = type("Decision", (), {"current_modality": Modality.NONE})()
    window.reliability_engine = type("Reliability", (), {"update": lambda self, **kwargs: None})()
    window.voice_reliability_tracker = VoiceReliabilityTracker()
    window.last_noise_score = 0.0
    window._last_voice_rms = 0.0
    window._append_log = lambda *args, **kwargs: None
    calls = []
    window._maybe_execute = lambda *args, **kwargs: calls.append(args)

    window._on_voice_recognition("open browser", -0.2, "OPEN_BROWSER", 0.02)

    assert calls and calls[0][0] == Modality.VOICE and calls[0][1] == ActionType.OPEN_BROWSER


def test_quiet_voice_above_threshold_is_accepted():
    assert is_voice_signal_sufficient(0.0015) is True
    assert is_voice_signal_sufficient(0.0007) is False


def test_voice_command_executes_even_when_auto_current_modality_is_elsewhere():
    window = MainWindow.__new__(MainWindow)
    window.app_state = AppState.ACTIVE
    window.manual_mode = Modality.NONE
    window.decision_engine = type("Decision", (), {"current_modality": Modality.GAZE})()
    window.reliability_engine = type("Reliability", (), {"voice": 90.0, "gaze": 80.0})()
    window.fusion_engine = type("Fusion", (), {"try_fuse": lambda *args, **kwargs: None})()
    window.last_gaze_point = None
    calls = []
    window._execute_event = lambda event, command: calls.append((event.modality, event.action, command))

    window._maybe_execute(Modality.VOICE, ActionType.CLICK, 90.0)

    assert calls and calls[0][0] == Modality.VOICE and calls[0][1] == ActionType.CLICK


def test_manual_voice_mode_allows_voice_command_execution():
    window = MainWindow.__new__(MainWindow)
    window.app_state = AppState.ACTIVE
    window.manual_mode = Modality.VOICE
    window.decision_engine = type("Decision", (), {"current_modality": Modality.GAZE})()
    calls = []
    window._execute_event = lambda event, command: calls.append((event.modality, event.action, command))

    window._maybe_execute(Modality.VOICE, ActionType.CLICK, 20.0)

    assert calls == [(Modality.VOICE, ActionType.CLICK, ActionType.CLICK.value)]


def test_scroll_down():
    assert parse_command("scroll down") == ActionType.SCROLL_DOWN
    assert parse_command("DOWN") == ActionType.SCROLL_DOWN


def test_scroll_up():
    assert parse_command("please scroll up now") == ActionType.SCROLL_UP
    assert parse_command("UP") == ActionType.SCROLL_UP


def test_double_click_before_click():
    assert parse_command("double click") == ActionType.DOUBLE_CLICK


def test_right_click_before_click():
    assert parse_command("right click") == ActionType.RIGHT_CLICK


def test_plain_click():
    assert parse_command("click") == ActionType.CLICK


def test_open_browser():
    assert parse_command("open browser") == ActionType.OPEN_BROWSER
    assert parse_command("Chrome") == ActionType.OPEN_BROWSER
    assert parse_command("YouTube") == ActionType.OPEN_YOUTUBE


def test_open_calculator():
    assert parse_command("open calculator") == ActionType.OPEN_CALCULATOR


def test_navigation():
    assert parse_command("go back") == ActionType.BACK
    assert parse_command("go forward") == ActionType.FORWARD


def test_natural_phrases_with_filler_words():
    assert parse_command("please click now") == ActionType.CLICK
    assert parse_command("can you open the browser") == ActionType.OPEN_BROWSER
    assert parse_command("please open the calculator") == ActionType.OPEN_CALCULATOR
    assert parse_command("can you go back please") == ActionType.BACK


def test_keyboard_commands():
    assert parse_command("copy") == ActionType.COPY
    assert parse_command("paste") == ActionType.PASTE
    assert parse_command("select all") == ActionType.SELECT_ALL


def test_unsupported_utterance_returns_none():
    assert parse_command("what's the weather today") is None


def test_empty_text_returns_none():
    assert parse_command("") is None
    assert parse_command(None) is None
