"""
Voice reliability scoring (PRD section 24).

faster-whisper does not provide a simple single confidence number for a
whole utterance out of the box (it exposes per-segment avg_logprob /
no_speech_prob). We derive a practical 0-100 reliability score from:
  - audio level (was there actually speech-level signal?)
  - noise level (ambient noise degrades recognition)
  - whether a valid command was matched
  - recent recognition success rate (rolling)
"""

from collections import deque
from dataclasses import dataclass, field
from typing import Deque


@dataclass
class VoiceReliabilityInputs:
    audio_level_ok: bool       # True if mic picked up speech-level audio
    noise_score: float         # 0-100, higher = noisier
    command_matched: bool      # True if parsed text matched supported vocabulary
    whisper_avg_logprob: float = 0.0  # optional, from faster-whisper segments; ~0 is confident, very negative is not


@dataclass
class VoiceReliabilityTracker:
    window: Deque[bool] = field(default_factory=lambda: deque(maxlen=10))

    def compute(self, inputs: VoiceReliabilityInputs) -> float:
        if not inputs.audio_level_ok:
            self.window.append(False)
            return 0.0

        # Background noise should reduce confidence, but a valid command that was
        # actually recognized should still be actionable. Otherwise the app hears
        # the phrase but rejects it before sending to the action layer.
        noise_penalty = min(35.0, inputs.noise_score * 0.25)
        base = 100.0 - noise_penalty

        # translate avg_logprob (~ -0.1 good, ~ -1.5+ bad) into a 0-1 multiplier
        logprob_component = max(
            0.0,
            min(1.0, 1.0 + (inputs.whisper_avg_logprob / 2.0))
        )

        base *= (0.8 + 0.2 * logprob_component)

        if not inputs.command_matched:
            base *= 0.5  # heavily discount unmatched/unsupported utterances
        else:
            # keep a valid command above the execution threshold even under moderate noise
            base = max(base, 60.0)

        self.window.append(inputs.command_matched)
        success_rate = sum(self.window) / len(self.window) if self.window else 0.0
        base = base * 0.8 + (success_rate * 100.0) * 0.2

        return max(0.0, min(100.0, base))
