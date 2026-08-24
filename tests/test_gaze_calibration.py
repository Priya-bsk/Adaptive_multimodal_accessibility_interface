from modalities.gaze.calibration import GazeCalibrator


def test_calibration_preserves_target_correspondence_with_reversed_axes():
    calibrator = GazeCalibrator(screen_width=1000, screen_height=800)
    samples = {
        "top_left": (1.0, 1.0),
        "top_right": (0.0, 1.0),
        "center": (0.5, 0.5),
        "bottom_left": (1.0, 0.0),
        "bottom_right": (0.0, 0.0),
    }
    for name, (raw_x, raw_y) in samples.items():
        calibrator.record_point(name, raw_x, raw_y)
    calibrator.finalize()

    assert calibrator.map_to_screen(*samples["top_left"]) == (0, 0)
    assert calibrator.map_to_screen(*samples["top_right"]) == (999, 0)
    assert calibrator.map_to_screen(*samples["bottom_left"]) == (0, 799)
    assert calibrator.map_to_screen(*samples["bottom_right"]) == (999, 799)