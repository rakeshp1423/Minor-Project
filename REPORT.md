# Project Report: AI-Powered Online Exam Cheating Detection System

## Project Overview

This repository implements an AI-powered proctoring system that analyzes webcam video, screen captures, and audio to detect suspicious behaviour during online exams. Major features include face-presence detection, gaze/eye-tracking, mouth movement detection, multi-face detection, object detection (for forbidden items), audio monitoring, a dashboard, and automated report generation.

## Architecture & Components

- **Entry point**: `src/main.py` — initializes components (recorders, detectors, alert system) and runs the main detection loop.
- **Detection**: `src/detection/` — contains specialized detectors:
  - `face_detection.py` — face presence detection using MTCNN (facenet-pytorch).
  - `eye_tracking.py` — eye aspect ratio (EAR) and gaze calculation using MediaPipe face mesh.
  - `mouth_detection.py` — monitors mouth movement (not expanded in this report but present in repo).
  - `multi_face.py` — detects presence of more than one face using MTCNN.
  - `object_detection.py` — YOLO (Ultralytics) integration to find forbidden objects (configurable).
  - `audio_detection.py` — listens for voice activity and optionally processes audio via Whisper.
- **Reporting**: `src/reporting/` — generates HTML/PDF reports with charts and images (`report_generator.py`, `templates/base_report.html`). Uses `pdfkit`/wkhtmltopdf for PDF export.
- **Dashboard**: `src/dashboard/app.py` — Flask-based visual interface (run separately).
- **Utilities**: `src/utils/` — support code for recording, alerts, logging, violation capture and persistence.

## Configuration

- Primary config file: `config/config.yaml`.
- Important configurable sections:
  - `video`: webcam source, resolution, fps, recording path.
  - `screen`: screen capture options and recording toggle.
  - `detection`: per-module thresholds and intervals (face, eyes, mouth, multi-face, objects, audio_monitoring).
  - `logging`: paths and alert cooldowns.
  - `reporting`: output directories and `wkhtmltopdf` path for Windows.

Example (excerpt):

```
reporting:
  image_dir: "./reports/generated/images"
  output_dir: "./reports/generated"
  wkhtmltopdf_path: "C:/Program Files/wkhtmltopdf/bin/wkhtmltopdf.exe"
```

## Dependencies

- See `requirements.txt` for a comprehensive list. Core libraries include:
  - `opencv-python`, `mediapipe`, `facenet-pytorch`, `torch`, `torchvision`, `ultralytics` (YOLO)
  - `flask`, `pyyaml`, `pdfkit`, `jinja2`, `matplotlib`, `Pillow`
  - Audio: `pyaudio`, `webrtcvad`, `openai-whisper` (optional)

Notes: GPU (CUDA) is used when available by FaceNet and YOLO; ensure compatible `torch` and GPU drivers if you expect real-time performance.

## How the Main Loop Works (`src/main.py`)

1. Load configuration from `config/config.yaml`.
2. Initialize loggers, alert system, violation capturer, recorders, and the `ReportGenerator`.
3. Optionally start the audio monitor and screen recorder.
4. Initialize detectors (FaceDetector, EyeTracker, MouthMonitor, MultiFaceDetector, ObjectDetector).
5. Start capturing frames from webcam and for each frame:
   - Run detectors on frame (some detectors skip frames to reduce load).
   - If violations are found (face disappeared, multiple faces, object detected, mouth moving), call the alert system, capture evidence, and log the violation.
   - Record video frames and display a preview window.
6. On exit, collect logged violations and call `ReportGenerator.generate_report()` to create a PDF/HTML report.

## Module Summaries

- `FaceDetector` (`src/detection/face_detection.py`)
  - Uses MTCNN from `facenet-pytorch`.
  - Skips detection based on `detection_interval` to reduce CPU/GPU load.
  - Tracks face disappearance duration and logs `FACE_DISAPPEARED` when threshold exceeded.

- `EyeTracker` (`src/detection/eye_tracking.py`)
  - Uses MediaPipe Face Mesh to extract eye landmarks.
  - Computes EAR to determine eye openness and computes horizontal offset against nose tip to estimate gaze direction.
  - Logs `EYE_MOVEMENT` if excessive gaze changes are observed.

- `MouthMonitor` (`src/detection/mouth_detection.py`)
  - (Present in repo) Monitors mouth landmark movement for `MOUTH_MOVING` violations.

- `MultiFaceDetector` (`src/detection/multi_face.py`)
  - Uses MTCNN to count faces and triggers `MULTIPLE_FACES` after a configurable consecutive frame threshold.

- `ObjectDetector` (`src/detection/object_detection.py`)
  - Uses Ultralytics YOLOv8; optimized to use a small `imgsz` and frame skipping for performance.
  - Configurable `min_confidence`, `detection_interval`, and `max_fps`.

- `AudioMonitor` (`src/detection/audio_detection.py`)
  - Performs fast heuristic voice detection (energy + ZCR) and optionally runs Whisper for transcription.
  - On detection, logs `VOICE_DETECTED` and can signal `SPEECH_VIOLATION` based on keywords.

- `ReportGenerator` (`src/reporting/report_generator.py`)
  - Renders `templates/base_report.html` and creates timeline and heatmap visualizations using `matplotlib`.
  - Exports PDF using `pdfkit` and a configured `wkhtmltopdf` binary.

- Utilities (`src/utils/`)
  - `violation_logger.py` persists violations to JSON and provides retrieval for report generation.
  - `video_utils.py`, `screen_capture.py`, `screenshot_utils.py` handle recording and capture of evidence frames.
  - `alert_system.py` exposes `speak_alert()` for audio warnings (gTTS/pygame/playsound).

## Running the Project (Windows / cmd)

1. Create a virtual environment and install dependencies:

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Ensure `wkhtmltopdf` is installed on Windows and `wkhtmltopdf_path` is set in `config/config.yaml`.

3. Run the main detection application:

```cmd
python src\main.py
```

4. (Optional) Run the dashboard in another terminal:

```cmd
python src\dashboard\app.py
```

5. Generated reports are saved under the directory configured in `reporting.output_dir` (default `./reports/generated`).

## Tests & Validation Suggestions

- Create small recorded sample sessions (video + audio) with controlled violations for unit/functional tests.
- Add a lightweight test harness that loads frames from a directory and validates detector outputs deterministically.
- Use CI to run static checks (flake8, mypy) on key modules and run the report generator with mocked violations.

## Privacy & Compliance Considerations

- The project captures and stores personally identifiable data (video, audio). Ensure consent and legal compliance before deployment.
- Secure storage for recordings and reports is mandatory; consider encryption and access controls.

## Recommendations & Next Steps

1. Add unit/integration tests for each detector using synthetic frames.
2. Add a configuration validation step to fail-fast on missing keys.
3. Provide a Dockerfile or lightweight deployment guide for reproducible environments (GPU vs CPU fallback).
4. Improve `violation_logger` to store timestamps in consistent format (the repo mix uses both ISO and custom formats like `YYYYMMDD_HHMMSS_fff`).
5. Consider rate-limiting or batching alerts to avoid spamming students with repeated audio warnings.

## Files Reviewed

- `README.md`, `requirements.txt`, `config/config.yaml`
- `src/main.py`
- `src/detection/*` (face_detection.py, eye_tracking.py, audio_detection.py, object_detection.py, multi_face.py, mouth_detection.py)
- `src/reporting/report_generator.py`, `src/reporting/templates/base_report.html`
- `src/utils/violation_logger.py` and other utils

---

Report created and saved to this repository as `REPORT.md`.
