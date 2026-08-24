"""
Adaptive Decision Engine.

Implements PRD sections 28-31:
  Rule 1 - Ignore modalities below the minimum reliability threshold.
  Rule 2 - If nothing is currently active, select the highest-reliability
           modality (must be >= minimum threshold).
  Rule 3 - Don't switch unnecessarily: keep the current modality active as
           long as it stays above STAY_THRESHOLD, unless another modality
           clearly outperforms it (Rule 4).
  Rule 4 - Switch when: new_score >= current_score + SWITCH_MARGIN.
  Temporal stability - a candidate modality must sustain its lead for
           SWITCH_CONFIRMATION_TIME seconds before the engine commits to
           switching, to avoid oscillation from single noisy frames.

This module has no dependency on hardware, MediaPipe, PyAutoGUI, or Qt so it
can be unit tested in isolation (see tests/test_decision_engine.py).
"""

from time import time
from typing import Optional

from config.settings import SETTINGS
from models.events import Modality, DecisionResult, ReliabilitySnapshot


class AdaptiveDecisionEngine:
    def __init__(self, settings=SETTINGS, clock=time):
        self.settings = settings
        self._clock = clock
        self.current_modality: Modality = Modality.NONE
        # Tracks a pending candidate modality that is currently outperforming
        # the active one, and since when it has been doing so.
        self._pending_candidate: Optional[Modality] = None
        self._pending_since: Optional[float] = None

    def reset(self):
        self.current_modality = Modality.NONE
        self._pending_candidate = None
        self._pending_since = None

    def _scores(self, snapshot: ReliabilitySnapshot):
        return {
            Modality.GESTURE: snapshot.gesture,
            Modality.VOICE: snapshot.voice,
            Modality.GAZE: snapshot.gaze,
        }

    def _eligible(self, scores: dict) -> dict:
        """Modalities at/above their minimum reliability threshold (Rule 1)."""
        minimums = {
            Modality.GESTURE: self.settings.GESTURE_MIN_RELIABILITY,
            Modality.VOICE: self.settings.VOICE_MIN_RELIABILITY,
            Modality.GAZE: self.settings.GAZE_MIN_RELIABILITY,
        }
        return {m: s for m, s in scores.items() if s >= minimums[m]}

    def decide(self, snapshot: ReliabilitySnapshot, now: Optional[float] = None) -> DecisionResult:
        """Evaluate reliability scores and return the modality that should be
        active right now, with a human-readable explanation.
        """
        now = now if now is not None else self._clock()
        scores = self._scores(snapshot)
        eligible = self._eligible(scores)

        # Rule: No reliable modality available -> pause.
        if not eligible:
            self.current_modality = Modality.NONE
            self._pending_candidate = None
            self._pending_since = None
            return DecisionResult(
                selected_modality=Modality.NONE,
                decision_reason="No reliable modality available. Interaction paused.",
                reliabilities=snapshot,
            )

        best_modality = max(eligible, key=eligible.get)
        best_score = eligible[best_modality]

        # Rule 2: nothing currently active -> pick the best eligible modality.
        if self.current_modality == Modality.NONE:
            self.current_modality = best_modality
            self._pending_candidate = None
            self._pending_since = None
            return DecisionResult(
                selected_modality=best_modality,
                decision_reason=f"{best_modality.value.title()} selected because it has the highest reliability.",
                reliabilities=snapshot,
            )

        current_score = scores.get(self.current_modality, 0.0)

        # Current modality dropped below its own minimum -> it's no longer eligible.
        current_still_eligible = self.current_modality in eligible

        # Rule 3: stay unless clearly outperformed, as long as current is healthy.
        if current_still_eligible and current_score > self.settings.STAY_THRESHOLD:
            # Even when healthy, a modality that "clearly outperforms" per Rule 4
            # can still take over -- but only after sustaining that lead.
            challenger = max(
                (m for m in eligible if m != self.current_modality),
                key=lambda m: eligible[m],
                default=None,
            )
            if challenger is not None and eligible[challenger] >= current_score + self.settings.SWITCH_MARGIN:
                return self._consider_switch(challenger, eligible[challenger], current_score, now, snapshot)
            self._pending_candidate = None
            self._pending_since = None
            return DecisionResult(
                selected_modality=self.current_modality,
                decision_reason=f"{self.current_modality.value.title()} remains active (reliability {current_score:.0f}%).",
                reliabilities=snapshot,
            )

        # Current modality is weak (<= STAY_THRESHOLD) or no longer eligible:
        # allow switching to the best available modality (Rule 4 style check,
        # but current is already weak so we don't require as strict a margin
        # once current has fallen out of eligibility).
        if not current_still_eligible:
            # Current modality fell below its minimum -- switch immediately
            # to best eligible modality (temporal confirmation still applies
            # to avoid a single dropped frame causing a switch).
            return self._consider_switch(best_modality, best_score, current_score, now, snapshot, forced=True)

        if best_modality != self.current_modality and best_score >= current_score + self.settings.SWITCH_MARGIN:
            return self._consider_switch(best_modality, best_score, current_score, now, snapshot)

        # No qualifying switch -> stay put.
        self._pending_candidate = None
        self._pending_since = None
        return DecisionResult(
            selected_modality=self.current_modality,
            decision_reason=f"{self.current_modality.value.title()} remains active (reliability {current_score:.0f}%).",
            reliabilities=snapshot,
        )

    def _consider_switch(self, candidate: Modality, candidate_score: float, current_score: float,
                          now: float, snapshot: ReliabilitySnapshot, forced: bool = False) -> DecisionResult:
        """Apply temporal stability: candidate must sustain its lead for
        SWITCH_CONFIRMATION_TIME seconds before we actually switch.
        """
        if self._pending_candidate != candidate:
            self._pending_candidate = candidate
            self._pending_since = now

        sustained = now - self._pending_since if self._pending_since is not None else 0.0

        if forced or sustained >= self.settings.SWITCH_CONFIRMATION_TIME:
            previous = self.current_modality
            self.current_modality = candidate
            self._pending_candidate = None
            self._pending_since = None
            if forced:
                reason = (f"Switched to {candidate.value.title()} because "
                          f"{previous.value.title()} reliability dropped below the minimum threshold.")
            else:
                reason = (f"Switched to {candidate.value.title()} because {candidate.value.title()} "
                          f"reliability ({candidate_score:.0f}%) is significantly higher than "
                          f"{previous.value.title()} ({current_score:.0f}%).")
            return DecisionResult(selected_modality=candidate, decision_reason=reason, reliabilities=snapshot)

        # Not sustained long enough yet -- keep current modality active.
        return DecisionResult(
            selected_modality=self.current_modality,
            decision_reason=(f"{candidate.value.title()} is outperforming "
                              f"{self.current_modality.value.title()}, confirming before switching..."),
            reliabilities=snapshot,
        )
