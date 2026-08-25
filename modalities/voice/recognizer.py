"""
Local speech recognition using faster-whisper (PRD section 22-24).

Hardware/library dependent (microphone + faster-whisper model). Kept
separate from commands.py (pure parsing logic) so that logic can be tested
without audio hardware or a downloaded model.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np

from config.settings import SETTINGS
from modalities.voice.commands import parse_command


def is_voice_signal_sufficient(rms: float, min_rms: float = SETTINGS.VOICE_SIGNAL_MIN_RMS) -> bool:
    """Accept quiet-but-usable speech without triggering on room noise."""
    if rms is None:
        return False
    return float(rms) >= min_rms


try:
    from faster_whisper import WhisperModel
    _HAS_WHISPER = True
except Exception:  # pragma: no cover
    WhisperModel = None
    _HAS_WHISPER = False

try:
    import sounddevice as sd
    _HAS_SD = True
except Exception:  # pragma: no cover
    sd = None
    _HAS_SD = False


@dataclass
class RecognitionResult:
    text: str
    avg_logprob: float
    command: Optional[str]  # ActionType.value or None


class VoiceRecognizer:
    def __init__(self, model_size: str = SETTINGS.WHISPER_MODEL_SIZE,
                 device: str = SETTINGS.WHISPER_DEVICE,
                 compute_type: str = SETTINGS.WHISPER_COMPUTE_TYPE):
        if not _HAS_WHISPER:
            raise RuntimeError(
                "faster-whisper is not installed. Run `pip install faster-whisper` "
                "to enable the voice modality."
            )
        self._model = WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe(self, audio: np.ndarray, sample_rate: int = SETTINGS.AUDIO_SAMPLE_RATE) -> RecognitionResult:
        """audio: float32 mono PCM array in range [-1, 1]."""
        segments, _info = self._model.transcribe(
            audio,
            language="en",
            beam_size=5,
            best_of=5,
            vad_filter=True,
            condition_on_previous_text=False,
            temperature=(0.0, 0.2, 0.4),
            word_timestamps=False,
        )
        text_parts = []
        logprobs = []
        for seg in segments:
            text_parts.append(seg.text)
            logprobs.append(seg.avg_logprob)

        text = " ".join(text_parts).strip()
        avg_logprob = sum(logprobs) / len(logprobs) if logprobs else -2.0
        action = parse_command(text)

        return RecognitionResult(text=text, avg_logprob=avg_logprob, command=action.value if action else None)


class MicrophoneStream:
    """Thin wrapper around sounddevice for blocking-record use inside a worker thread."""

    def __init__(self, sample_rate: int = SETTINGS.AUDIO_SAMPLE_RATE):
        if not _HAS_SD:
            raise RuntimeError(
                "sounddevice is not installed/available. Run `pip install sounddevice` "
                "and ensure a working microphone/audio backend."
            )
        self.sample_rate = sample_rate

    def record_block(self, seconds: float = SETTINGS.AUDIO_BLOCK_SECONDS) -> np.ndarray:
        audio = sd.rec(int(seconds * self.sample_rate), samplerate=self.sample_rate,
                        channels=1, dtype="float32")
        sd.wait()
        return audio.flatten()

    @staticmethod
    def rms_level(audio: np.ndarray) -> float:
        if audio is None or len(audio) == 0:
            return 0.0
        return float(np.sqrt(np.mean(np.square(audio))))
