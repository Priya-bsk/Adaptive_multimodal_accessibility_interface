# Adaptive Multimodal Accessibility Interface

A local Windows desktop application (Python + PySide6) that lets a user control
basic computer operations with **hand gestures**, **voice commands**, or
**eye gaze** — and automatically switches to whichever modality is currently
most reliable. Built from the accompanying PRD, phases 1–10.

> "Instead of forcing the user to adapt to a fixed input method, the interface
> adapts to whichever input method is currently most reliable."

---

## 1. What's included

```
adaptive-accessibility/
├── app.py                     # Entry point: python app.py
├── requirements.txt
├── pytest.ini
├── config/settings.py         # All tunable thresholds, centralized
├── models/events.py           # Shared data classes (InputEvent, Modality, etc.)
├── adaptive/
│   ├── decision_engine.py     # Rules 1-4 + temporal-stability switching logic
│   ├── fusion_engine.py       # Voice(action) + Gaze(target) fusion
│   └── reliability_engine.py  # Aggregates/normalizes 0-100 reliability scores
├── actions/controller.py      # Only layer that calls PyAutoGUI (cooldowns, e-stop)
├── context/analyzer.py        # Lighting / noise / visibility (GOOD/MEDIUM/POOR)
├── modalities/
│   ├── gesture/  (detector.py, gestures.py, reliability.py)
│   ├── voice/    (recognizer.py, commands.py, reliability.py)
│   └── gaze/     (tracker.py, calibration.py, reliability.py)
├── eventlog/event_logger.py   # JSONL local logging (renamed from PRD's
│                                 "logging/" to avoid shadowing the stdlib
│                                 `logging` module — see note below)
├── ui/
│   ├── main_window.py         # Dashboard: wires everything together
│   ├── camera_widget.py / confidence_widget.py / microphone_widget.py / status_widget.py
│   ├── workers.py             # QThread workers for camera + voice (keeps UI responsive)
│   └── styles.qss             # Dark modern theme
└── tests/
    ├── test_decision_engine.py
    ├── test_fusion.py
    ├── test_commands.py
    └── test_action_controller.py
```

**Note on the `logging/` → `eventlog/` rename:** the PRD's suggested folder
name `logging/` would shadow Python's standard library `logging` module if
the project root is ever placed on `sys.path` such that `import logging`
resolves to this package instead. To avoid that footgun, the same
responsibility described in PRD §37 lives in `eventlog/` instead. No other
structural changes were made.

---

## 2. Requirements

* **OS:** Windows 10/11 (PyAutoGUI keyboard shortcuts like `alt+left` for
  back/forward and the calculator launcher target Windows; the rest of the
  app runs cross-platform).
* **Python:** 3.10 – 3.11 recommended (MediaPipe wheels lag behind the very
  latest Python releases — check MediaPipe's PyPI page if you're on 3.12+).
* A **webcam** and a **microphone**.
* Roughly 1–2 GB free disk for the Whisper model cache (downloaded once on
  first run).

---

## 3. Setup

```powershell
# 1. Clone/unzip the project, then from the project root:
python -m venv venv
venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. (First run only) faster-whisper will download the "base" model
#    automatically the first time the voice module starts. This requires
#    an internet connection once; after that it's cached locally.
```

If `pyautogui` import fails on a machine without a display/X server (e.g.
CI), the app falls back to a no-op backend automatically — this only matters
for local desktop use, so on a normal Windows machine it just works.

---

## 4. Running the application

```powershell
python app.py
```

On launch you'll see the dashboard initialize each subsystem:

```
Camera       ✓ Ready
Microphone   ✓ Ready
Gesture      ✓ Ready
Eye Tracking ✓ Ready
Voice        ✓ Ready
```

Then:

1. Click **START INTERACTION** to begin processing camera/mic input and
   allow the Action Layer to control the mouse/keyboard.
2. Watch the **Modality Reliability** panel — Gesture / Voice / Gaze bars
   update continuously.
3. The **Current Mode** panel and **Decision Explanation** banner show what's
   active and why.
4. Switch to a specific modality any time via **Interaction Mode → GESTURE /
   VOICE / GAZE**, or leave it on **AUTO**.
5. Press **STOP INTERACTION** at any time to immediately halt all
   computer-control actions (the app itself keeps running).

### Gaze calibration

Eye-gaze mouse control needs a short 5-point calibration (top-left,
top-right, center, bottom-left, bottom-right) before it can map your gaze to
screen coordinates accurately. The `GazeCalibrator` class in
`modalities/gaze/calibration.py` implements this; wire it into a simple
on-screen calibration dialog if you want a guided flow (the MVP ships the
calibration engine and its unit-testable math — a dedicated calibration
*wizard UI* was left as a follow-up per the PRD's "simple calibration is
sufficient" guidance).

---

## 5. Running the tests

The test suite covers everything in the PRD's "Testing Requirements" (§46)
that does **not** require a camera, microphone, or display — the Decision
Engine, Fusion Engine, voice Command Parser, and the Action Controller
(with PyAutoGUI mocked out).

```powershell
pip install pytest
pytest -v
```

Expected: **50 passed**. These were run and verified in the build
environment before packaging (hardware-dependent modules — `detector.py`,
`tracker.py`, `recognizer.py`, and the `ui/` package — were verified to
import and byte-compile cleanly, but exercising them end-to-end requires a
real camera/microphone/display on your machine).

---

## 6. Supported gestures, voice commands, and gaze actions

| Modality | Input | Action |
|---|---|---|
| Gesture | Pinch (thumb↔index) | Left click |
| Gesture | Swipe up / down | Scroll up / down |
| Gesture | Fist | Drag (press-and-hold) |
| Gesture | Open palm | Pause gesture control |
| Voice | "click" / "double click" / "right click" | Mouse click variants |
| Voice | "scroll up" / "scroll down" | Scroll up/down by 50 wheel units |
| Voice | "go back" / "go forward" | Browser/window navigation |
| Voice | "open browser" / "Chrome" | Open Google in the default browser |
| Voice | "YouTube" / "open YouTube" | Open YouTube in the default browser |
| Voice | "open calculator" | Launch the Windows calculator |
| Voice | "copy" / "paste" / "select all" | Keyboard shortcuts |
| Gaze | Look around | Move mouse cursor |
| Gaze | Blink | Left click |
| Voice + Gaze | "click" while looking at a target | Click at gaze position (fusion) |


Voice commands are matched case-insensitively and may include common filler
words, for example: "please click", "can you open Chrome", or "please scroll
down now". In manual **VOICE** mode, a recognized command needs at least 20%
voice reliability to execute. In **AUTO** mode, the normal 50% action threshold
applies.

---

## 7. Configuration

All thresholds live in `config/settings.py` (PRD §45) — nothing is
hard-coded elsewhere. Key values:

```python
GESTURE_MIN_RELIABILITY = 50
GOOD_RELIABILITY        = 75
SWITCH_MARGIN            = 10
SWITCH_CONFIRMATION_TIME = 0.75   # seconds
FUSION_THRESHOLD         = 75
ACTION_COOLDOWN          = 0.6    # seconds
```

Adjust these to tune sensitivity/stability without touching engine code.

---

## 8. Safety behaviors implemented

* Action cooldown between any two executed actions.
* Gesture debounce (one physical gesture → one action) and hand-must-return-
  to-neutral before a repeat pinch triggers again.
* Blink debounce (one blink → one click).
* Voice commands outside the supported vocabulary are ignored.
* Low-confidence input (below each modality's minimum reliability) is never
  executed.
* Visible **STOP INTERACTION** button — immediately halts all OS-level
  actions; the app itself stays open.
* Camera/microphone/model init failures are caught and reported in the log
  panel instead of crashing the app; the system continues with whatever
  modalities remain available.

---

## 9. Known MVP simplifications (intentional, per PRD non-goals)

* No cloud backend, accounts, or database — local JSONL logs only, no raw
  audio/video is ever stored.
* Gaze tracking is approximate (MediaPipe Face Mesh + iris landmarks + a
  simple linear 5-point calibration), not medical-grade eye tracking.
* Voice vocabulary is intentionally small and fixed (PRD §22).
* Fusion supports exactly one pattern: voice supplies the action, gaze
  supplies the target — no three-way fusion.

---

## 10. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `RuntimeError: OpenCV/MediaPipe are not available` | `pip install opencv-python mediapipe` |
| `RuntimeError: faster-whisper is not installed` | `pip install faster-whisper` |
| Camera panel shows "Camera unavailable" | Another app may be using the webcam, or `CAMERA_INDEX` in `config/settings.py` needs to point at a different device index |
| Voice never triggers | Check Windows microphone privacy settings and that `sounddevice` can see an input device (`python -c "import sounddevice; print(sounddevice.query_devices())"`) |
| App feels laggy | Camera/voice processing already run on background `QThread`s (see `ui/workers.py`); lower `CAMERA_WIDTH`/`CAMERA_HEIGHT` in settings if your machine is CPU-bound |
