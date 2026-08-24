from modalities.gaze.reliability import GazeReliabilityInputs, compute_gaze_reliability


def test_closed_eyes_have_no_gaze_reliability():
    assert compute_gaze_reliability(GazeReliabilityInputs(
        face_detected=True,
        eyes_detected=False,
        eye_landmark_visibility=1.0,
        gaze_stability=1.0,
    )) == 0.0


def test_open_eyes_can_have_gaze_reliability():
    assert compute_gaze_reliability(GazeReliabilityInputs(
        face_detected=True,
        eyes_detected=True,
        eye_landmark_visibility=1.0,
        gaze_stability=1.0,
    )) == 100.0
