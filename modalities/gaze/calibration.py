"""
Simple 5-point gaze calibration (PRD section 27).

Maps raw normalized eye-position readings to screen coordinates using a
basic linear fit per axis. This is intentionally simple -- not a
medical-grade eye tracker.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

CALIBRATION_POINTS = ["top_left", "top_right", "center", "bottom_left", "bottom_right"]


@dataclass
class GazeCalibrator:
    screen_width: int
    screen_height: int
    samples: Dict[str, Tuple[float, float]] = field(default_factory=dict)  # raw eye reading per point
    _fit_x: Tuple[float, float, float] = (1.0, 0.0, 0.0)  # affine raw x/y -> screen x
    _fit_y: Tuple[float, float, float] = (0.0, 1.0, 0.0)
    calibrated: bool = False

    def record_point(self, point_name: str, raw_x: float, raw_y: float):
        if point_name not in CALIBRATION_POINTS:
            raise ValueError(f"Unknown calibration point: {point_name}")
        self.samples[point_name] = (raw_x, raw_y)

    def is_complete(self) -> bool:
        return all(p in self.samples for p in CALIBRATION_POINTS)

    def finalize(self):
        """Fit a 2D affine mapping using each sample's target correspondence."""
        if not self.is_complete():
            raise RuntimeError("Calibration incomplete; all 5 points must be recorded first.")

        import numpy as np

        target_positions = {
            "top_left": (0.0, 0.0),
            "top_right": (float(self.screen_width - 1), 0.0),
            "center": (self.screen_width / 2.0, self.screen_height / 2.0),
            "bottom_left": (0.0, float(self.screen_height - 1)),
            "bottom_right": (float(self.screen_width - 1), float(self.screen_height - 1)),
        }
        raw = np.array([[self.samples[name][0], self.samples[name][1], 1.0]
                        for name in CALIBRATION_POINTS], dtype=float)
        targets_x = np.array([target_positions[name][0] for name in CALIBRATION_POINTS])
        targets_y = np.array([target_positions[name][1] for name in CALIBRATION_POINTS])
        fit_x, _, _, _ = np.linalg.lstsq(raw, targets_x, rcond=None)
        fit_y, _, _, _ = np.linalg.lstsq(raw, targets_y, rcond=None)

        self._fit_x = (float(fit_x[0]), float(fit_x[1]), float(fit_x[2]))
        self._fit_y = (float(fit_y[0]), float(fit_y[1]), float(fit_y[2]))
        self.calibrated = True

    def map_to_screen(self, raw_x: float, raw_y: float) -> Tuple[int, int]:
        ax, bx, cx = self._fit_x
        ay, by, cy = self._fit_y
        screen_x = raw_x * ax + raw_y * bx + cx
        screen_y = raw_x * ay + raw_y * by + cy
        screen_x = max(0, min(self.screen_width - 1, screen_x))
        screen_y = max(0, min(self.screen_height - 1, screen_y))
        return int(screen_x), int(screen_y)
