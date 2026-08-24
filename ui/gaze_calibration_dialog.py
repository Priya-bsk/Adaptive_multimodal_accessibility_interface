"""Full-screen five-point calibration overlay for eye-gaze control."""

from collections import deque
from statistics import median
from time import monotonic
from typing import Callable, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from modalities.gaze.calibration import CALIBRATION_POINTS


class GazeCalibrationDialog(QDialog):
    """Collect stable raw gaze samples at five visible screen targets."""

    def __init__(self, raw_samples: Callable[[], list[tuple[float, float]]], parent=None):
        super().__init__(parent)
        self._raw_samples = raw_samples
        self._point_index = 0
        self._stable_frames = 0
        self._samples_for_point = deque(maxlen=24)
        self._last_sample = None
        self._settle_until = 0.0
        self._screen = QGuiApplication.primaryScreen()
        self._geometry = self._screen.geometry() if self._screen else None
        self._target_positions = self._make_target_positions()
        self.completed_samples: dict[str, tuple[float, float]] = {}

        self.setWindowTitle("Gaze Calibration")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setModal(True)
        if self._geometry:
            self.setGeometry(self._geometry)
        self.setStyleSheet(
            "QDialog { background-color: #10131a; color: #f5f7fb; }"
            "QLabel { color: #f5f7fb; }"
            "QPushButton { background-color: #2a3344; color: #ffffff; padding: 10px 18px; "
            "border-radius: 6px; font-weight: 700; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        self.instruction = QLabel()
        self.instruction.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.instruction.setStyleSheet("font-size: 20px; font-weight: 700;")
        layout.addWidget(self.instruction)
        layout.addStretch()
        self.target = QLabel("●", self)
        self.target.setAlignment(Qt.AlignCenter)
        self.target.setFixedSize(70, 70)
        self.target.setStyleSheet("color: #4f8cff; font-size: 54px;")
        layout.addStretch()
        self.cancel_button = QPushButton("CANCEL")
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button, alignment=Qt.AlignHCenter)

        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._collect_sample)
        self._timer.start()
        self._show_current_point()
        self.target.show()
        self.target.raise_()

    def _make_target_positions(self):
        if not self._geometry:
            return [(0, 0)] * len(CALIBRATION_POINTS)
        margin_x = max(80, int(self._geometry.width() * 0.10))
        margin_y = max(100, int(self._geometry.height() * 0.12))
        left = self._geometry.left() + margin_x
        right = self._geometry.right() - margin_x
        top = self._geometry.top() + margin_y
        bottom = self._geometry.bottom() - margin_y
        center = self._geometry.center()
        return [(left, top), (right, top), (center.x(), center.y()),
                (left, bottom), (right, bottom)]

    def _show_current_point(self):
        point_name = CALIBRATION_POINTS[self._point_index]
        self.instruction.setText(
            f"Look at the blue target: {point_name.replace('_', ' ').upper()}\n"
            "Keep your head still while the sample is captured."
        )
        x, y = self._target_positions[self._point_index]
        origin_x = self._geometry.left() if self._geometry else 0
        origin_y = self._geometry.top() if self._geometry else 0
        self.target.move(
            x - origin_x - self.target.width() // 2,
            y - origin_y - self.target.height() // 2,
        )
        self.target.raise_()
        self._samples_for_point.clear()
        self._stable_frames = 0
        samples = self._raw_samples()
        self._last_sample = samples[-1] if samples else None
        self._settle_until = monotonic() + 1.0

    def _collect_sample(self):
        samples = self._raw_samples()
        if not samples or samples[-1] == self._last_sample:
            self._stable_frames = 0
            return
        self._last_sample = samples[-1]
        if monotonic() < self._settle_until:
            return
        self._samples_for_point.append(samples[-1])
        if len(self._samples_for_point) < 16:
            return
        x_values = [sample[0] for sample in self._samples_for_point]
        y_values = [sample[1] for sample in self._samples_for_point]
        if max(x_values) - min(x_values) > 0.08 or max(y_values) - min(y_values) > 0.08:
            self._samples_for_point.clear()
            return

        raw_x = median(sample[0] for sample in self._samples_for_point)
        raw_y = median(sample[1] for sample in self._samples_for_point)
        self.completed_samples[CALIBRATION_POINTS[self._point_index]] = (raw_x, raw_y)
        self._point_index += 1
        self._stable_frames = 0
        self._samples_for_point.clear()
        if self._point_index >= len(CALIBRATION_POINTS):
            self._timer.stop()
            self.accept()
        else:
            self._show_current_point()

    def closeEvent(self, event):
        self._timer.stop()
        super().closeEvent(event)
