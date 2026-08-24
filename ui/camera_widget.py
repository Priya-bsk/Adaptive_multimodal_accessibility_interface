"""Live camera panel (PRD section 10): displays the annotated webcam feed."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class CameraWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.video_label = QLabel("Camera initializing…")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(480, 320)
        self.video_label.setStyleSheet(
            "background-color: #05060a; border-radius: 10px; color: #6d7488;"
        )
        layout.addWidget(self.video_label)

        self.detection_summary = QLabel("Face: —   Hands: —   Eyes: —")
        self.detection_summary.setStyleSheet("color: #9aa3b8; padding-top: 6px;")
        layout.addWidget(self.detection_summary)

    def update_frame(self, bgr_frame):
        """bgr_frame: numpy array (H, W, 3) in BGR order, as produced by OpenCV."""
        import cv2  # local import: keeps this widget importable without OpenCV installed

        mirrored_frame = cv2.flip(bgr_frame, 1)
        rgb = cv2.cvtColor(mirrored_frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(qimg).scaled(
            self.video_label.width(), self.video_label.height(),
            Qt.KeepAspectRatio, Qt.SmoothTransformation,
        )
        self.video_label.setPixmap(pixmap)

    def update_detection_summary(self, face: bool, hands: bool, eyes: bool):
        def mark(v):
            return "✓" if v else "✕"
        self.detection_summary.setText(f"Face: {mark(face)}   Hands: {mark(hands)}   Eyes: {mark(eyes)}")

    def show_unavailable(self, message: str = "Camera unavailable"):
        self.video_label.setText(message)
