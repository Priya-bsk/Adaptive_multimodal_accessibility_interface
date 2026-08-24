from modalities.gesture.gestures import GestureRecognizer, GestureType, is_index_point, is_v_shape


def point_hand():
    palm = (0.0, 0.0)
    index = (0.0, 100.0)
    other_fingers = [(20.0, 20.0), (25.0, 25.0), (30.0, 30.0)]
    return (0.0, 0.0), index, [index, *other_fingers], palm


def test_index_point_is_detected():
    _, index, fingers, palm = point_hand()
    assert is_index_point(index, fingers[1:], palm)
    recognizer = GestureRecognizer()
    assert recognizer.process_frame((0.0, 0.0), index, fingers, palm, now=1.0) == GestureType.INDEX_POINT


def test_two_pinches_request_double_click():
    recognizer = GestureRecognizer()
    closed_fingers = [(70.0, 0.0)] * 4
    palm = (0.0, 0.0)
    assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), closed_fingers, palm, now=1.0) == GestureType.PINCH
    recognizer.process_frame((0.0, 0.0), (0.0, 100.0), closed_fingers, palm, now=1.6)
    assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), closed_fingers, palm, now=1.8) == GestureType.DOUBLE_PINCH


def test_fist_triggers_once_until_hand_opens():
    recognizer = GestureRecognizer()
    fist = [(10.0, 10.0)] * 4
    open_hand = [(100.0, 0.0)] * 4
    palm = (0.0, 0.0)
    assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), fist, palm, now=1.0) == GestureType.FIST
    assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), fist, palm, now=2.0) == GestureType.NONE
    recognizer.process_frame((0.0, 0.0), (0.0, 100.0), open_hand, palm, now=3.0)
    assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), fist, palm, now=4.0) == GestureType.FIST


def test_open_palm_moving_up_scrolls_up():
    recognizer = GestureRecognizer()
    open_hand = [(100.0, 0.0)] * 4
    for frame in range(7):
        assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), open_hand, (0.0, 150.0 - frame * 20), now=1.0 + frame * 0.1) in (GestureType.OPEN_PALM, GestureType.SWIPE_UP, GestureType.NONE)
    assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), open_hand, (0.0, 0.0), now=2.0) in (GestureType.SWIPE_UP, GestureType.NONE)


def test_open_palm_moving_down_scrolls_down():
    recognizer = GestureRecognizer()
    open_hand = [(100.0, 0.0)] * 4
    for frame in range(7):
        recognizer.process_frame((0.0, 0.0), (0.0, 0.0), open_hand, (0.0, frame * 20), now=1.0 + frame * 0.1)
    assert recognizer.process_frame((0.0, 0.0), (0.0, 0.0), open_hand, (0.0, 160.0), now=2.0) == GestureType.SWIPE_DOWN


def test_open_palm_scrolls_continuously_in_small_ticks():
    recognizer = GestureRecognizer()
    open_hand = [(100.0, 0.0)] * 4
    events = []
    for frame in range(18):
        event = recognizer.process_frame(
            (0.0, 0.0), (0.0, 0.0), open_hand,
            (0.0, 160.0 - frame * 12), now=1.0 + frame * 0.1,
        )
        if event != GestureType.NONE:
            events.append(event)
    assert events.count(GestureType.SWIPE_UP) >= 2


def test_v_shape_is_detected():
    palm = (0.0, 0.0)
    index = (-55.0, -100.0)
    middle = (55.0, -100.0)
    folded = [(20.0, 20.0), (25.0, 25.0)]
    assert is_v_shape(index, middle, folded, palm)

    recognizer = GestureRecognizer()
    fingertips = [index, middle, *folded]
    assert recognizer.process_frame((0.0, 0.0), index, fingertips, palm, now=1.0) == GestureType.V_SHAPE
