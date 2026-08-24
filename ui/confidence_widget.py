"""Reliability panel: three progress bars (Gesture / Voice / Gaze) with GOOD/MODERATE/POOR labels."""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar

from adaptive.reliability_engine import ReliabilityEngine


class ReliabilityBar(QWidget):
    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 6)
        header = QHBoxLayout()
        self.name_label = QLabel(name)
        self.name_label.setStyleSheet("font-weight: 700;")
        self.pct_label = QLabel("0%")
        header.addWidget(self.name_label)
        header.addStretch()
        header.addWidget(self.pct_label)
        layout.addLayout(header)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        layout.addWidget(self.bar)

    def set_value(self, value: float):
        value = int(round(value))
        self.bar.setValue(value)
        self.pct_label.setText(f"{value}%")
        level = ReliabilityEngine.label_for(value).lower()
        self.bar.setProperty("level", level)
        self.bar.style().unpolish(self.bar)
        self.bar.style().polish(self.bar)


class ConfidenceWidget(QWidget):
    """Displays gesture/voice/gaze reliability scores (PRD section 13)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.gesture_bar = ReliabilityBar("GESTURE")
        self.voice_bar = ReliabilityBar("VOICE")
        self.gaze_bar = ReliabilityBar("EYE GAZE")
        layout.addWidget(self.gesture_bar)
        layout.addWidget(self.voice_bar)
        layout.addWidget(self.gaze_bar)

    def update_scores(self, gesture: float, voice: float, gaze: float):
        self.gesture_bar.set_value(gesture)
        self.voice_bar.set_value(voice)
        self.gaze_bar.set_value(gaze)
