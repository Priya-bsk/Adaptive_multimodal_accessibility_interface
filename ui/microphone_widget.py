"""Microphone panel: real-time volume bar + noise/status labels (PRD section 11)."""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar


class MicrophoneWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        vol_row = QHBoxLayout()
        vol_row.addWidget(QLabel("Volume"))
        layout.addLayout(vol_row)

        self.volume_bar = QProgressBar()
        self.volume_bar.setRange(0, 100)
        self.volume_bar.setTextVisible(False)
        layout.addWidget(self.volume_bar)

        info_row = QHBoxLayout()
        self.signal_label = QLabel("Speech Level: —")
        self.noise_label = QLabel("Background Noise: —")
        self.status_label = QLabel("Status: —")
        self.status_label.setStyleSheet("font-weight: 700;")
        info_row.addWidget(self.signal_label)
        info_row.addStretch()
        info_row.addWidget(self.noise_label)
        info_row.addStretch()
        info_row.addWidget(self.status_label)
        layout.addLayout(info_row)

    def update_levels(self, volume_pct: float, noise_pct: float, status: str):
        self.volume_bar.setValue(int(volume_pct))
        self.signal_label.setText(f"Speech Level: {volume_pct:.1f}%")
        self.noise_label.setText(f"Background Noise: {noise_pct:.1f}%")
        self.status_label.setText(f"Status: {status}")
        color = {"GOOD": "#34c77b", "MEDIUM": "#f2b84b", "POOR": "#ef5a5a"}.get(status, "#e8eaf0")
        self.status_label.setStyleSheet(f"font-weight: 700; color: {color};")
