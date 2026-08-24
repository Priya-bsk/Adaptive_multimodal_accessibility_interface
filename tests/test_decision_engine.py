from adaptive.decision_engine import AdaptiveDecisionEngine
from models.events import Modality, ReliabilitySnapshot


def snap(g, v, z):
    return ReliabilitySnapshot(gesture=g, voice=v, gaze=z)


def test_initial_selection_picks_highest_reliability():
    engine = AdaptiveDecisionEngine()
    result = engine.decide(snap(90, 60, 70), now=0.0)
    assert result.selected_modality == Modality.GESTURE
    assert "highest reliability" in result.decision_reason.lower()


def test_switch_after_sustained_lead():
    engine = AdaptiveDecisionEngine()
    # Start on Gesture with a weak score so Rule 3's "healthy" branch doesn't
    # apply and the switch check is exercised, mirroring the PRD example:
    # Current Gesture 60, Voice 85 -> Switch to Voice.
    engine.decide(snap(60, 20, 20), now=0.0)
    assert engine.current_modality == Modality.GESTURE

    # Voice now clearly outperforms; must sustain the lead before switching.
    r1 = engine.decide(snap(60, 85, 20), now=0.1)
    assert r1.selected_modality == Modality.GESTURE  # not yet confirmed

    r2 = engine.decide(snap(60, 85, 20), now=1.0)  # past SWITCH_CONFIRMATION_TIME
    assert r2.selected_modality == Modality.VOICE
    assert "switched to voice" in r2.decision_reason.lower()


def test_stays_when_current_is_healthy_and_not_clearly_beaten():
    engine = AdaptiveDecisionEngine()
    engine.decide(snap(82, 30, 30), now=0.0)
    assert engine.current_modality == Modality.GESTURE

    # Voice 86 vs Gesture 82: margin is only 4, below SWITCH_MARGIN (10) -> stay.
    result = engine.decide(snap(82, 86, 30), now=1.0)
    assert result.selected_modality == Modality.GESTURE
    assert "remains active" in result.decision_reason.lower()


def test_all_below_minimum_pauses_interaction():
    engine = AdaptiveDecisionEngine()
    engine.decide(snap(90, 20, 20), now=0.0)  # get gesture active first
    result = engine.decide(snap(40, 20, 30), now=1.0)
    assert result.selected_modality == Modality.NONE
    assert "paused" in result.decision_reason.lower()


def test_no_oscillation_from_a_single_noisy_frame():
    engine = AdaptiveDecisionEngine()
    engine.decide(snap(82, 20, 20), now=0.0)
    assert engine.current_modality == Modality.GESTURE

    # One bad frame for gesture, immediately followed by recovery.
    engine.decide(snap(58, 20, 20), now=0.1)
    result = engine.decide(snap(83, 20, 20), now=0.2)
    assert result.selected_modality == Modality.GESTURE


def test_forced_switch_when_current_drops_below_its_minimum():
    engine = AdaptiveDecisionEngine()
    engine.decide(snap(90, 20, 20), now=0.0)
    assert engine.current_modality == Modality.GESTURE

    result = engine.decide(snap(10, 70, 20), now=0.1)  # gesture collapses below min (50)
    assert result.selected_modality == Modality.VOICE
