"""
QThread worker objects (PRD sections 39-41).

All camera/MediaPipe/Whisper processing happens here, off the GUI thread.
Results are published to the UI exclusively via Qt signals.
"""

from time import perf_counter

from PySide6.QtCore import QObject, QThread, Signal

from config.settings import SETTINGS
from context.analyzer import ContextAnalyzer
from modalities.voice.recognizer import is_voice_signal_sufficient


class CameraWorker(QObject):
    """Continuously grabs frames, runs hand + face/eye detection, and emits results."""

    frame_ready = Signal(object)          # annotated BGR frame (numpy array)
    gesture_result = Signal(object, float, object)  # GestureType, reliability, normalized cursor position
    gaze_result = Signal(object)          # dict from GazeTracker.process
    detection_summary = Signal(bool, bool, bool)  # face, hands, eyes
    lighting_ready = Signal(float)
    error = Signal(str)
    started_ok = Signal()

    def __init__(self, camera_index: int = SETTINGS.CAMERA_INDEX, parent=None):
        super().__init__(parent)
        self.camera_index = camera_index
        self._running = False
        self._cap = None
        self._hand_detector = None
        self._gaze_tracker = None
        self._context = ContextAnalyzer()

    def start(self):
        import cv2

        self._running = True
        try:
            self._cap = cv2.VideoCapture(self.camera_index)
            if not self._cap.isOpened():
                raise RuntimeError("Camera could not be opened.")
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, SETTINGS.CAMERA_WIDTH)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, SETTINGS.CAMERA_HEIGHT)
        except Exception as e:
            self.error.emit(f"Camera unavailable: {e}")
            self._running = False
            return

        try:
            from modalities.gesture.detector import HandDetector
            from modalities.gaze.tracker import GazeTracker
            self._hand_detector = HandDetector()
            self._gaze_tracker = GazeTracker()
        except Exception as e:
            self.error.emit(f"Detection models unavailable: {e}")
            # Continue running the raw camera feed even if MediaPipe fails to load.

        self.started_ok.emit()
        self._loop()

    def _loop(self):
        frame_interval = 1.0 / max(1, SETTINGS.CAMERA_FPS_TARGET)
        while self._running:
            frame_started = perf_counter()
            ok, frame = self._cap.read()
            if not ok:
                continue

            lighting = self._context.estimate_lighting(frame)
            self.lighting_ready.emit(lighting)

            annotated = frame
            hands_detected = False
            face_detected = False
            eyes_detected = False

            if self._hand_detector is not None:
                try:
                    annotated, gesture, gesture_reliability, cursor_position = self._hand_detector.process(annotated, lighting)
                    hands_detected = gesture_reliability > 0 or self._hand_detector._last_landmarks is not None
                    self.gesture_result.emit(gesture, gesture_reliability, cursor_position)
                except Exception as e:
                    self.error.emit(f"Gesture processing error: {e}")

            if self._gaze_tracker is not None:
                try:
                    gaze_out = self._gaze_tracker.process(annotated)
                    face_detected = gaze_out.get("face_detected", False)
                    eyes_detected = gaze_out.get("eyes_detected", False)
                    self.gaze_result.emit(gaze_out)
                except Exception as e:
                    self.error.emit(f"Gaze processing error: {e}")

            self.detection_summary.emit(face_detected, hands_detected, eyes_detected)
            self.frame_ready.emit(annotated)

            elapsed = perf_counter() - frame_started
            remaining = frame_interval - elapsed
            if remaining > 0:
                QThread.msleep(int(remaining * 1000))

    def stop(self):
        self._running = False
        if self._cap is not None:
            self._cap.release()
        if self._hand_detector is not None:
            self._hand_detector.close()
        if self._gaze_tracker is not None:
            self._gaze_tracker.close()


class VoiceWorker(QObject):
    """Continuously records short audio blocks, transcribes them, and emits results."""

    recognition_ready = Signal(str, float, object, float)  # text, avg_logprob, command (str|None), rms
    level_ready = Signal(float, float, float)              # rms, noise_score, signal_score
    error = Signal(str)
    started_ok = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._recognizer = None
        self._mic = None
        self._context = ContextAnalyzer()
        self._noise_floor_rms = SETTINGS.AUDIO_NOISE_FLOOR_RMS

    def start(self):
        try:
            from modalities.voice.recognizer import VoiceRecognizer, MicrophoneStream
            self._recognizer = VoiceRecognizer()
            self._mic = MicrophoneStream()
        except Exception as e:
            self.error.emit(f"Voice module unavailable: {e}")
            self._running = False
            return

        self._running = True
        self.started_ok.emit()
        self._loop()

    def _loop(self):
        from modalities.voice.recognizer import MicrophoneStream
        while self._running:
            try:
                audio = self._mic.record_block()
            except Exception as e:
                self.error.emit(f"Microphone error: {e}")
                break

            rms = MicrophoneStream.rms_level(audio)
            voice_active = is_voice_signal_sufficient(rms)
            if not voice_active:
                self._noise_floor_rms = (0.9 * self._noise_floor_rms) + (0.1 * rms)
            noise_score = self._context.estimate_noise(self._noise_floor_rms)
            signal_score = self._context.estimate_signal_level(
                rms,
                signal_floor=max(SETTINGS.VOICE_SIGNAL_MIN_RMS, self._noise_floor_rms * 1.5),
                signal_ceiling=self._noise_floor_rms + 0.08,
            )
            self.level_ready.emit(rms, noise_score, signal_score)

            if not voice_active:
                continue  # skip transcription for near-silence / very quiet speech

            if noise_score > 80 and rms < 0.004:
                continue

            try:
                result = self._recognizer.transcribe(audio)
                self.recognition_ready.emit(result.text, result.avg_logprob, result.command, rms)
            except Exception as e:
                self.error.emit(f"Transcription error: {e}")

    def stop(self):
        self._running = False


def make_thread(worker: QObject) -> QThread:
    """Move a worker onto a new QThread and wire start()/finished cleanup."""
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.start)
    return thread
