"""
Main dashboard window (PRD sections 9, 14-16, 33, 51-55).

Wires together: camera/mic panels, environment + reliability panels,
current-mode / decision-explanation panels, manual mode radio buttons,
fusion panel, start/pause/stop controls, and the recent-events log list.

All hardware/model processing happens in ui/workers.py on background
QThreads; this window only reacts to signals and never blocks.
"""

import os
from time import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QRadioButton, QButtonGroup, QListWidget, QSplitter, QGridLayout, QFrame,
    QSizePolicy, QScrollArea, QDialog,
)
from collections import deque

from config.settings import SETTINGS
from models.events import (
    Modality, ActionType, AppState, InputEvent, LogRecordDecision, LogRecordAction,
)
from adaptive.decision_engine import AdaptiveDecisionEngine
from adaptive.fusion_engine import FusionEngine
from adaptive.reliability_engine import ReliabilityEngine
from actions.controller import ActionController
from context.analyzer import ContextAnalyzer, EnvironmentState
from eventlog.event_logger import EventLogger

from ui.camera_widget import CameraWidget
from ui.microphone_widget import MicrophoneWidget
from ui.confidence_widget import ConfidenceWidget
from ui.status_widget import StatusPill, LabeledStatusRow, make_card
from ui.workers import CameraWorker, VoiceWorker, make_thread

from modalities.gesture.gestures import GestureType, GESTURE_TO_ACTION
from modalities.voice.reliability import VoiceReliabilityTracker, VoiceReliabilityInputs
from modalities.gaze.calibration import GazeCalibrator
from ui.gaze_calibration_dialog import GazeCalibrationDialog
from modalities.voice.recognizer import is_voice_signal_sufficient


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Adaptive Accessibility Interface")
        self.setMinimumSize(SETTINGS.WINDOW_MIN_WIDTH, SETTINGS.WINDOW_MIN_HEIGHT)

        # ---- Backend engines ----
        self.reliability_engine = ReliabilityEngine()
        self.decision_engine = AdaptiveDecisionEngine()
        self.fusion_engine = FusionEngine()
        self.action_controller = ActionController(on_action=self._on_action_executed)
        self.context_analyzer = ContextAnalyzer()
        self.logger = EventLogger()
        self.voice_reliability_tracker = VoiceReliabilityTracker()
        self.gaze_calibrator = GazeCalibrator(screen_width=1920, screen_height=1080)

        # ---- State ----
        self.app_state = AppState.INITIALIZING
        self.manual_mode: Modality = Modality.NONE  # NONE == AUTO
        self.last_gaze_point = None
        self._smoothed_gaze_point = None
        self.last_gaze_reliability = 0.0
        self.last_voice_action = None
        self.last_voice_confidence = 0.0
        self.last_noise_score = 0.0
        self._last_voice_rms = 0.0
        self.last_lighting = 100.0
        self._last_voice_score = 0.0
        self._gaze_raw_samples = deque(maxlen=120)

        self._build_ui()
        self._wire_timer()
        self._init_workers()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(16, 16, 16, 16)
        body_layout.setSpacing(16)

        body_layout.addWidget(self._build_left_column(), stretch=3)
        body_layout.addWidget(self._build_right_column(), stretch=2)

        body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        scroll_area = QScrollArea()
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(body)
        root.addWidget(scroll_area, stretch=1)

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setFixedHeight(72)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 10, 20, 10)

        title = QLabel("Adaptive Accessibility Interface")
        title.setObjectName("AppTitle")
        layout.addWidget(title)
        layout.addStretch()

        self.system_status_pill = StatusPill("INITIALIZING")
        self.mode_auto_manual_label = QLabel("Mode: AUTO")
        self.mode_auto_manual_label.setStyleSheet("font-weight: 700; padding: 0 16px;")
        self.current_input_label = QLabel("Current Input: —")
        self.current_input_label.setStyleSheet("font-weight: 700; padding: 0 16px;")

        layout.addWidget(self.system_status_pill)
        layout.addWidget(self.mode_auto_manual_label)
        layout.addWidget(self.current_input_label)
        return header

    def _build_left_column(self) -> QWidget:
        col = QWidget()
        layout = QVBoxLayout(col)
        layout.setSpacing(16)

        # Camera card
        cam_card, cam_layout = make_card("Live Camera")
        self.camera_widget = CameraWidget()
        cam_layout.addWidget(self.camera_widget)
        cam_card.setMinimumHeight(365)
        layout.addWidget(cam_card, stretch=3)

        row = QHBoxLayout()

        mic_card, mic_layout = make_card("Microphone")
        self.microphone_widget = MicrophoneWidget()
        mic_layout.addWidget(self.microphone_widget)
        row.addWidget(mic_card)

        env_card, env_layout = make_card("Environment")
        self.env_rows = {
            "lighting": LabeledStatusRow("Lighting:"),
            "noise": LabeledStatusRow("Background Noise:"),
            "face": LabeledStatusRow("Face Visibility:"),
            "hand": LabeledStatusRow("Hand Visibility:"),
            "eye": LabeledStatusRow("Eye Visibility:"),
        }
        for r in self.env_rows.values():
            env_layout.addWidget(r)
        row.addWidget(env_card)

        layout.addLayout(row, stretch=1)

        # Decision explanation banner
        decision_card, decision_layout = make_card("Decision Explanation")
        self.decision_banner = QLabel("Waiting for system to initialize…")
        self.decision_banner.setObjectName("DecisionBanner")
        self.decision_banner.setWordWrap(True)
        decision_layout.addWidget(self.decision_banner)
        layout.addWidget(decision_card, stretch=1)

        # Recent events log
        log_card, log_layout = make_card("Recent Events")
        self.log_list = QListWidget()
        self.log_list.setObjectName("LogList")
        self.log_list.setMinimumHeight(160)
        log_layout.addWidget(self.log_list)
        layout.addWidget(log_card, stretch=1)

        return col

    def _build_right_column(self) -> QWidget:
        col = QWidget()
        layout = QVBoxLayout(col)
        layout.setSpacing(16)

        # Reliability panel
        rel_card, rel_layout = make_card("Modality Reliability")
        self.confidence_widget = ConfidenceWidget()
        rel_layout.addWidget(self.confidence_widget)
        layout.addWidget(rel_card)

        # Current mode panel
        mode_card, mode_layout = make_card("Current Mode")
        self.current_mode_label = QLabel("—")
        self.current_mode_label.setStyleSheet("font-size: 28px; font-weight: 800;")
        self.current_mode_reliability_label = QLabel("Reliability: —")
        self.current_mode_status_pill = StatusPill("READY")
        mode_layout.addWidget(self.current_mode_label)
        mode_layout.addWidget(self.current_mode_reliability_label)
        mode_layout.addWidget(self.current_mode_status_pill)
        layout.addWidget(mode_card)

        # Fusion panel
        fusion_card, fusion_layout = make_card("Multimodal Input (Voice + Gaze)")
        self.fusion_status_label = QLabel("Not available")
        self.fusion_status_label.setWordWrap(True)
        fusion_layout.addWidget(self.fusion_status_label)
        layout.addWidget(fusion_card)

        # Manual mode selection
        manual_card, manual_layout = make_card("Interaction Mode")
        self.mode_group = QButtonGroup(self)
        self.radio_auto = QRadioButton("AUTO")
        self.radio_gesture = QRadioButton("GESTURE")
        self.radio_voice = QRadioButton("VOICE")
        self.radio_gaze = QRadioButton("GAZE")
        self.radio_auto.setChecked(True)
        for i, rb in enumerate([self.radio_auto, self.radio_gesture, self.radio_voice, self.radio_gaze]):
            self.mode_group.addButton(rb, i)
            manual_layout.addWidget(rb)
        self.mode_group.idClicked.connect(self._on_manual_mode_changed)
        layout.addWidget(manual_card)

        # Controls
        controls_card, controls_layout = make_card("Controls")
        self.start_button = QPushButton("START INTERACTION")
        self.start_button.setObjectName("StartButton")
        self.pause_button = QPushButton("PAUSE")
        self.pause_button.setObjectName("PauseButton")
        self.stop_button = QPushButton("STOP INTERACTION")
        self.stop_button.setObjectName("StopButton")
        self.calibrate_gaze_button = QPushButton("CALIBRATE GAZE")
        self.calibrate_gaze_button.setObjectName("CalibrateButton")
        self.start_button.clicked.connect(self._on_start_clicked)
        self.pause_button.clicked.connect(self._on_pause_clicked)
        self.stop_button.clicked.connect(self._on_stop_clicked)
        self.calibrate_gaze_button.clicked.connect(self._on_calibrate_gaze)
        for b in [self.start_button, self.pause_button, self.stop_button, self.calibrate_gaze_button]:
            b.setMinimumHeight(48)
            controls_layout.addWidget(b)
        layout.addWidget(controls_card)

        layout.addStretch()
        return col

    # ------------------------------------------------------------------
    # Workers
    # ------------------------------------------------------------------
    def _init_workers(self):
        self.camera_worker = CameraWorker()
        self.camera_thread = make_thread(self.camera_worker)
        self.camera_worker.frame_ready.connect(self.camera_widget.update_frame)
        self.camera_worker.detection_summary.connect(self._on_detection_summary)
        self.camera_worker.gesture_result.connect(self._on_gesture_result)
        self.camera_worker.gaze_result.connect(self._on_gaze_result)
        self.camera_worker.lighting_ready.connect(self._on_lighting_ready)
        self.camera_worker.error.connect(self._on_component_error("Camera/Gesture/Gaze"))
        self.camera_worker.started_ok.connect(lambda: self._mark_component_ready("Camera"))

        self.voice_worker = VoiceWorker()
        self.voice_thread = make_thread(self.voice_worker)
        self.voice_worker.recognition_ready.connect(self._on_voice_recognition)
        self.voice_worker.level_ready.connect(self._on_voice_level)
        self.voice_worker.error.connect(self._on_component_error("Voice"))
        self.voice_worker.started_ok.connect(lambda: self._mark_component_ready("Voice"))

        self._ready_components = set()

    def _mark_component_ready(self, name: str):
        self._ready_components.add(name)
        if self.app_state == AppState.INITIALIZING:
            self.app_state = AppState.READY
            self.system_status_pill.set_level("READY")

    def _on_component_error(self, component_name: str):
        def handler(message: str):
            self._append_log(f"[ERROR] {component_name}: {message}")
        return handler

    # ------------------------------------------------------------------
    # Start / Pause / Stop
    # ------------------------------------------------------------------
    def _on_start_clicked(self):
        if not self.camera_thread.isRunning():
            self.camera_thread.start()
        if not self.voice_thread.isRunning():
            self.voice_thread.start()
        self.action_controller.resume()
        self.app_state = AppState.ACTIVE
        self.system_status_pill.set_level("ACTIVE")
        self._append_log("System started.")

    def _on_pause_clicked(self):
        self.app_state = AppState.PAUSED
        self.system_status_pill.set_level("PAUSED")
        self.action_controller.stop()
        self._append_log("System paused by user.")

    def _on_stop_clicked(self):
        self.action_controller.stop()
        self.app_state = AppState.PAUSED
        self.system_status_pill.set_level("PAUSED")
        self._append_log("STOP pressed: all computer-control actions halted.")

    def _on_calibrate_gaze(self):
        if not self.camera_thread.isRunning():
            self.camera_thread.start()
        screen = QGuiApplication.primaryScreen()
        if not screen:
            self._append_log("[ERROR] Gaze calibration: no primary screen found.")
            return
        geometry = screen.geometry()
        dialog = GazeCalibrationDialog(lambda: list(self._gaze_raw_samples), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self._append_log("Gaze calibration cancelled.")
            return

        self.gaze_calibrator = GazeCalibrator(geometry.width(), geometry.height())
        for point_name, (raw_x, raw_y) in dialog.completed_samples.items():
            self.gaze_calibrator.record_point(point_name, raw_x, raw_y)
        self.gaze_calibrator.finalize()
        self._smoothed_gaze_point = None
        self._append_log("Gaze calibration completed. Eye mouse control is ready.")

    def _on_manual_mode_changed(self, idx: int):
        mapping = {0: Modality.NONE, 1: Modality.GESTURE, 2: Modality.VOICE, 3: Modality.GAZE}
        self.manual_mode = mapping[idx]
        self.mode_auto_manual_label.setText(f"Mode: {'AUTO' if self.manual_mode == Modality.NONE else 'MANUAL'}")
        self.decision_engine.reset()
        self._append_log(f"Manual mode set to {self.manual_mode.value if self.manual_mode != Modality.NONE else 'AUTO'}.")

    # ------------------------------------------------------------------
    # Worker signal handlers -- update raw signal caches (cheap, no OS calls)
    # ------------------------------------------------------------------
    def _on_detection_summary(self, face: bool, hands: bool, eyes: bool):
        self.camera_widget.update_detection_summary(face, hands, eyes)
        env = self.context_analyzer.build_state(
            face_detected=face, face_landmark_ratio=1.0 if face else 0.0,
            hand_detected=hands, hand_landmark_ratio=1.0 if hands else 0.0,
            eyes_detected=eyes, eye_landmark_ratio=1.0 if eyes else 0.0,
        )
        env.lighting_score = self.last_lighting
        env.noise_score = self.last_noise_score
        self._update_environment_panel(env)

    def _on_lighting_ready(self, lighting: float):
        self.last_lighting = lighting

    def _on_gesture_result(self, gesture, reliability: float, cursor_position=None):
        self.reliability_engine.update(gesture=reliability)
        if gesture == GestureType.INDEX_POINT and cursor_position:
            screen = QGuiApplication.primaryScreen()
            if screen:
                geometry = screen.geometry()
                self._maybe_execute(
                    Modality.GESTURE,
                    ActionType.MOVE_MOUSE,
                    reliability,
                    params={
                        "x": geometry.left() + int((1.0 - cursor_position[0]) * geometry.width()),
                        "y": geometry.top() + int(cursor_position[1] * geometry.height()),
                    },
                )
        if gesture and gesture != GestureType.NONE:
            action_name = GESTURE_TO_ACTION.get(gesture)
            if action_name:
                self._maybe_execute(Modality.GESTURE, ActionType[action_name], reliability)

    def _on_gaze_result(self, gaze_out: dict):
        self.reliability_engine.update(gaze=gaze_out.get("reliability", 0.0))
        self.last_gaze_reliability = gaze_out.get("reliability", 0.0)
        raw = gaze_out.get("raw_gaze")
        if raw:
            self._gaze_raw_samples.append(raw)
        if raw and self.gaze_calibrator.calibrated:
            screen = QGuiApplication.primaryScreen()
            mapped_x, mapped_y = self.gaze_calibrator.map_to_screen(*raw)
            if screen:
                geometry = screen.geometry()
                safe_margin = SETTINGS.CURSOR_SAFE_MARGIN
                mapped_x = geometry.left() + max(
                    safe_margin, min(geometry.width() - safe_margin - 1, mapped_x)
                )
                mapped_y = geometry.top() + max(
                    safe_margin, min(geometry.height() - safe_margin - 1, mapped_y)
                )
            if self._smoothed_gaze_point is None:
                self._smoothed_gaze_point = (mapped_x, mapped_y)
            else:
                alpha = SETTINGS.GAZE_SMOOTHING
                delta_x = mapped_x - self._smoothed_gaze_point[0]
                delta_y = mapped_y - self._smoothed_gaze_point[1]
                if abs(delta_x) < SETTINGS.GAZE_DEADZONE_PX and abs(delta_y) < SETTINGS.GAZE_DEADZONE_PX:
                    mapped_x, mapped_y = self._smoothed_gaze_point
                else:
                    self._smoothed_gaze_point = (
                        int(self._smoothed_gaze_point[0] + alpha * delta_x),
                        int(self._smoothed_gaze_point[1] + alpha * delta_y),
                    )
            self.last_gaze_point = self._smoothed_gaze_point
            self._maybe_execute(Modality.GAZE, ActionType.MOVE_MOUSE, self.last_gaze_reliability,
                                 params={"x": self.last_gaze_point[0], "y": self.last_gaze_point[1]})
        if gaze_out.get("blink") and self.last_gaze_point:
            self._maybe_execute(Modality.GAZE, ActionType.CLICK, self.last_gaze_reliability,
                                 params={"x": self.last_gaze_point[0], "y": self.last_gaze_point[1]})

    def _on_voice_level(self, rms: float, noise_score: float, signal_score: float = None):
        self._last_voice_rms = rms
        self.last_noise_score = noise_score
        if signal_score is None:
            signal_score = self.context_analyzer.estimate_signal_level(rms)
        volume_pct = min(100.0, signal_score)
        status = "GOOD" if signal_score >= 50 else ("MEDIUM" if signal_score >= 25 else "POOR")
        self.microphone_widget.update_levels(volume_pct, noise_score, status)

        if not is_voice_signal_sufficient(rms):
            self.last_voice_confidence = 0.0
            self.reliability_engine.update(voice=0.0)
            self._last_voice_score = 0.0

    def _on_voice_recognition(self, text: str, avg_logprob: float, command, rms: float = 0.0):
        action = ActionType[command] if command else None
        self.last_voice_action = action
        self._last_voice_rms = float(rms)
        reliability = self.voice_reliability_tracker.compute(VoiceReliabilityInputs(
            audio_level_ok=is_voice_signal_sufficient(self._last_voice_rms),
            noise_score=self.last_noise_score,
            command_matched=action is not None,
            whisper_avg_logprob=avg_logprob,
        ))
        self.last_voice_confidence = reliability
        self._last_voice_score = reliability
        self.reliability_engine.update(voice=reliability)
        if text:
            self._append_log(f'Heard: "{text}"')
        if action:
            self._maybe_execute(Modality.VOICE, action, reliability)

    # ------------------------------------------------------------------
    # Environment panel
    # ------------------------------------------------------------------
    def _update_environment_panel(self, env: EnvironmentState):
        self.env_rows["lighting"].set_value(env.lighting_label)
        self.env_rows["noise"].set_value(f"{env.noise_label} ({env.noise_score:.1f}%)")
        self.env_rows["face"].set_value(env.face_visibility_label)
        self.env_rows["hand"].set_value(env.hand_visibility_label)
        self.env_rows["eye"].set_value(env.eye_visibility_label)

    # ------------------------------------------------------------------
    # Decision loop (runs on a UI QTimer -- pure math, safe on GUI thread)
    # ------------------------------------------------------------------
    def _wire_timer(self):
        self.timer = QTimer(self)
        self.timer.setInterval(SETTINGS.UI_REFRESH_MS)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _tick(self):
        snapshot = self.reliability_engine.snapshot()
        self.confidence_widget.update_scores(snapshot.gesture, snapshot.voice, snapshot.gaze)

        if self.manual_mode != Modality.NONE:
            selected = self.manual_mode
            reason = f"Manual mode: only {selected.value.title()} interaction is enabled."
        else:
            result = self.decision_engine.decide(snapshot)
            selected = result.selected_modality
            reason = result.decision_reason
            self._maybe_log_decision(snapshot, selected, reason)

        self._update_mode_panels(selected, snapshot, reason)
        self._update_fusion_panel(snapshot)

    _last_logged_reason = None

    def _maybe_log_decision(self, snapshot, selected, reason):
        if reason == self._last_logged_reason:
            return
        self._last_logged_reason = reason
        self.logger.log_decision(LogRecordDecision(
            timestamp=time(), gesture_score=snapshot.gesture, voice_score=snapshot.voice,
            gaze_score=snapshot.gaze, current_mode=self.decision_engine.current_modality.value,
            selected_mode=selected.value, decision_reason=reason,
        ))
        self._append_log(reason)

    def _update_mode_panels(self, selected: Modality, snapshot, reason: str):
        display_mode = selected.value if selected != Modality.NONE else "PAUSED"
        self.current_input_label.setText(f"Current Input: {display_mode}")
        self.current_mode_label.setText(display_mode)
        score = {
            Modality.GESTURE: snapshot.gesture, Modality.VOICE: snapshot.voice,
            Modality.GAZE: snapshot.gaze,
        }.get(selected)
        self.current_mode_reliability_label.setText(
            f"Reliability: {score:.0f}%" if score is not None else "Reliability: —"
        )
        self.current_mode_status_pill.set_level("ACTIVE" if selected != Modality.NONE else "PAUSED")
        self.decision_banner.setText(reason)

    def _update_fusion_panel(self, snapshot):
        available = self.fusion_engine.is_available(snapshot.voice, snapshot.gaze)
        if available:
            self.fusion_status_label.setText(
                f"Voice: {snapshot.voice:.0f}%   Gaze: {snapshot.gaze:.0f}%\n"
                f"Recommended: VOICE + GAZE — say a click command while looking at your target."
            )
        else:
            self.fusion_status_label.setText(
                f"Not available (requires both Voice and Gaze ≥ {SETTINGS.FUSION_THRESHOLD}%)."
            )

    # ------------------------------------------------------------------
    # Action execution + fusion arbitration
    # ------------------------------------------------------------------
    def _maybe_execute(self, modality: Modality, action: ActionType, confidence: float, params=None):
        if self.app_state != AppState.ACTIVE:
            return
        if self.manual_mode != Modality.NONE and self.manual_mode != modality:
            return

        if self.manual_mode != Modality.NONE:
            auto_allowed = modality == self.manual_mode
        else:
            auto_allowed = (
                modality == Modality.VOICE or
                self.decision_engine.current_modality in (modality, Modality.NONE)
            )
        if not auto_allowed:
            return

        # Try fusion first if both voice+gaze are strong and this is a compatible voice action.
        if modality == Modality.VOICE and self.manual_mode == Modality.NONE:
            fused = self.fusion_engine.try_fuse(
                action, confidence, self.last_gaze_point,
                self.reliability_engine.voice, self.reliability_engine.gaze,
            )
            if fused:
                self._execute_event(fused, command=action.value)
                return

        event = InputEvent(modality=modality, action=action, confidence=confidence, parameters=params)
        self._execute_event(event, command=action.value)

    def _execute_event(self, event: InputEvent, command: str):
        manual_voice_threshold = None
        if self.manual_mode == Modality.VOICE and event.modality == Modality.VOICE:
            manual_voice_threshold = SETTINGS.MANUAL_VOICE_MIN_RELIABILITY
        executed = self.action_controller.execute(event, min_confidence=manual_voice_threshold)
        if executed:
            self.logger.log_action(LogRecordAction(
                timestamp=time(), modality=event.modality.value, command=command,
                action=event.action.value, confidence=event.confidence,
            ))

    def _on_action_executed(self, event: InputEvent):
        self._append_log(f"{event.modality.value} | {event.action.value} | {event.confidence:.0f}%")

    # ------------------------------------------------------------------
    # Logging UI
    # ------------------------------------------------------------------
    def _append_log(self, text: str):
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_list.addItem(f"{ts} | {text}")
        self.log_list.scrollToBottom()
        while self.log_list.count() > SETTINGS.MAX_RECENT_EVENTS:
            self.log_list.takeItem(0)

    # ------------------------------------------------------------------
    def closeEvent(self, event):
        self.action_controller.stop()
        for worker, thread in [(self.camera_worker, self.camera_thread), (self.voice_worker, self.voice_thread)]:
            if thread.isRunning():
                worker.stop()
                thread.quit()
                thread.wait(2000)
        super().closeEvent(event)
