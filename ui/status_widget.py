"""Small reusable status widgets: colored pills and labeled GOOD/MEDIUM/POOR rows."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QLabel, QHBoxLayout, QVBoxLayout, QFrame

LEVEL_COLORS = {
    "GOOD": "#34c77b",
    "MEDIUM": "#f2b84b",
    "MODERATE": "#f2b84b",
    "POOR": "#ef5a5a",
    "ACTIVE": "#34c77b",
    "PAUSED": "#f2b84b",
    "ERROR": "#ef5a5a",
    "READY": "#4f8cff",
    "INITIALIZING": "#9aa3b8",
}


class StatusPill(QLabel):
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setObjectName("StatusPill")
        self.setAlignment(Qt.AlignCenter)
        self.set_level(text)

    def set_level(self, level: str):
        self.setText(f"● {level}")
        color = LEVEL_COLORS.get(level.upper(), "#4f8cff")
        self.setStyleSheet(f"background-color: {color}22; color: {color}; border: 1px solid {color};")


class LabeledStatusRow(QWidget):
    """One row like: 'Lighting:   GOOD'  -- text label always shown alongside
    color so no information is conveyed through color alone (accessibility req)."""

    def __init__(self, label: str, value: str = "—", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        self.name_label = QLabel(label)
        self.name_label.setStyleSheet("color: #9aa3b8;")
        self.value_label = QLabel(value)
        self.value_label.setStyleSheet("font-weight: 700;")
        layout.addWidget(self.name_label)
        layout.addStretch()
        layout.addWidget(self.value_label)

    def set_value(self, value: str):
        self.value_label.setText(value)
        status = value.strip().upper().split(maxsplit=1)[0]
        color = LEVEL_COLORS.get(status, "#e8eaf0")
        self.value_label.setStyleSheet(f"font-weight: 700; color: {color};")


def make_card(title: str) -> tuple[QFrame, QVBoxLayout]:
    """Create a rounded 'card' container with a title label; returns (frame, content_layout)."""
    frame = QFrame()
    frame.setProperty("class", "Card")
    frame.setStyleSheet(
        "QFrame { background-color: #1a1d26; border: 1px solid #262b38; border-radius: 14px; }"
    )
    outer = QVBoxLayout(frame)
    outer.setContentsMargins(16, 14, 16, 16)
    title_label = QLabel(title.upper())
    title_label.setStyleSheet("font-size: 12px; font-weight: 700; color: #9aa3b8; letter-spacing: 1px;")
    outer.addWidget(title_label)
    content = QVBoxLayout()
    outer.addLayout(content)
    return frame, content
