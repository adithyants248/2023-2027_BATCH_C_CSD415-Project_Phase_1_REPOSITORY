# Phase 5.8 inspection report

**Inspection date:** 2026-12-31
**Repository:** Sookshma Dharshini AI
**Branch / HEAD:** `main` / `cb6980e` (`v0.6.0-phase-5-ai-integration`)
**Initial worktree:** pre-existing untracked `experiments/` (contains Phase 5.7); no tracked modifications. Phase 5.7 artifacts are left untouched.

## Repository and architecture

- `frontend/`: React 19 + Vite 8, authenticated pages for dashboard, upload, live monitoring, alert history and settings. `LiveMonitoringPage.jsx` requests browser camera access, captures one JPEG at a time and sends authenticated `POST /api/monitoring/frame` requests. It avoids overlapping requests, so the live queue is effectively bounded to one in-flight frame; it retries after failures.
- `backend/`: FastAPI, SQLAlchemy and SQLite. Authenticated upload and monitoring routes call the `AIWorkerClient`, which starts the separate worker process. `LiveMonitoringService` serializes each session and persists confirmed events idempotently by source event identifier. Upload inference results and diagnostics are attached to `AnalysisHistory.processing_details`; uncertain uploads do not create alert rows.
- `ai_runtime/worker.py`: loopback-only authenticated HTTP worker. It loads YOLO and the Skeleton GRU once, maintains per-session pose/event buffers and performs both upload and live inference. The current implementation is pose-only despite the GuardianEye package having video and fusion modules.
- The external GuardianEye checkout was inspected as a read-only reference. No source or checkpoint changes are planned. Its `TemporalVideoClassifier`, `CnnLstmClassifier`, `ScoreFusion`, preprocessing, and crop implementation are the source of truth for the added branch.

## Models and exact local resources

All five expected checkpoint resources exist in GuardianEye `artifacts/checkpoints/`:

| Checkpoint | Bytes | SHA-256 |
|---|---:|---|
| `yolo11n-pose.pt` | 6,255,593 | `869e83fcdffdc7371fa4e34cd8e51c838cc729571d1635e5141e3075e9319dc0` |
| `pose_skeleton_gru.pt` | 199,923 | `788057fb5b450ef04a065ff0c59fccd9531d6f84250d453c6148b4ab84da6b5d` |
| `video_cnn_lstm.pt` | 5,280,375 | `5432fea610698ae718b1743ca0a77b4d60af6c7c6917f3b7cc7c98ee8d9497bb` |
| `pose_classifier.joblib` | 436,028 | `c71d75b8c28969dabf47fa38a72befe1cf3cc02d287f4f60d119850641b8112b` |
| `fusion_meta.json` | 185 | `920f7da7fe3ab09d451ad896cd224297d3e8d4b103a844e2daba23747f535e9c` |

The active Sookshma config points to local YOLO and GRU checkpoints, with `fallback_model_name: null`, but has no video or fusion configuration yet. GuardianEye's video checkpoint is a MobileNetV3-small + LSTM checkpoint with its architecture stored in the checkpoint. The reference inference code reads `clip_length`, `image_size`, `sample_fps`, `temperature`, `input_mode`, and optional crop parameters from the checkpoint. Its current checkpoint uses 16 frames, 112-pixel RGB inputs, ImageNet normalization, 8 FPS, a smoothed person crop, and calibrated sigmoid output. The fusion file contains a fitted logistic meta-classifier: intercept `-3.5956713028987255`, pose coefficient `3.366422531245168`, video coefficient `3.277748369218927`; there is no interaction coefficient.

Checkpoint file hashes were checked against `configs/checkpoints.json`. Package compatibility, model load success and runtime performance remain to be validated by the integration and tests.

## Existing thresholds and decision flow

- User setting defaults: score threshold `0.70`, verification/persistence `2.5 s`.
- Worker uses the configured GRU sequence length/minimum frame count and 16 FPS sampling model; it resets the temporal state on invalid cadence/gaps. Upload final state also requires source cadence support and at least 75% valid-pose coverage in the current continuous segment.
- Existing event engine distinguishes `IDLE`, `POSSIBLE_EVENT`, `FALL_CANDIDATE`, `ALERTED`, and `COOLDOWN`; a candidate must persist. The repetition guard can hold an alert.
- Live persistence only occurs after a confirmed worker incident. It checks an existing analysis by session+incident source before inserting. Current details identify only Skeleton GRU and do not expose branch contributions.
- `backend/data/sookshma_dharshini.db` is present and must not be reset or deleted.

## Live and upload transport

Browser timestamps are monotonic seconds from session start, attached as `X-Frame-Timestamp`; FastAPI validates JPEG type, size, dimensions and decode before passing the frame to the worker. The worker rejects duplicate/out-of-order timestamps and can reset temporal buffers on a gap. Browser capture/transmission and AI are currently sequential (no unbounded backlog). The configured UI cadence defaults to 16 FPS, while the prior Phase 5.7 offline CPU comparison measured roughly 10.0–11.7 sampled frames/s across full-video runs; that experiment is not a live benchmark. Physical camera, permission, browser refresh and disconnect behavior cannot be claimed without a manual browser session.

Uploads are validated and staged by FastAPI, passed to `/analyze-video` in the worker, sampled at the GRU target cadence, and persisted with diagnostics. Worker session exclusivity currently means concurrent live and upload inference cannot share the single YOLO tracker/model safely.

## Existing tests and versions

- Backend tests: `backend/tests/test_monitoring.py`, `test_persistence.py`, `test_video_processing.py`.
- AI runtime tests: `ai_runtime/test_worker.py`.
- Frontend scripts: `npm run lint`, `npm run build`.
- Sookshma backend/runtime dependencies are isolated in separate `.venv` directories. Runtime direct requirements pin Ultralytics 8.4.228, lap 0.5.14, OpenCV 5.1.0.95, NumPy 2.6.0, Pydantic 2.14.4 and PyYAML 6.0.5; `installed-versions.txt` and the environments will be queried during validation. Frontend manifest specifies React 19.3.1, Vite 8.4.5 and oxlint 1.98.0 (lockfile is authoritative for installed versions).

## Prior measured evidence

Phase 5.7 compared ten curated GuardianEye showcase videos. Pose and fusion each confirmed 2/5 fall-labeled clips, classified 3/5 normal clips as Normal and left the remainder Uncertain. CNN-only confirmed 2/5 fall clips but produced 2/5 confirmed false positives on non-fall clips. Fusion preserved all pose-only final labels on this set. All four modes were below the 16 FPS target on CPU (about 10.0–11.7 effective sampled FPS). This small set is descriptive, not an accuracy claim. Its report and result files are preserved.

## Compatibility findings and planned changes

The checkpoint and reference code are present, and the existing AI environment already includes the PyTorch dependency needed by the GRU. The integration will use GuardianEye reference code without modifying it, load one CNN-LSTM instance in the Sookshma worker, maintain a bounded 16-frame clip, and use the checkpoint's own person crop/preprocessing. Meta fusion is used only when a current pose score and current video score are both available; pose-only is explicit during warmup or if the CNN branch is unavailable. No weighted or hand-tuned fusion fallback will be invented. The pose threshold and temporal persistence remain unchanged.

Known issues to investigate while implementing: live response schemas currently omit detailed temporal/branch fields, live UI describes only pose-GRU, upload model naming says pose-only, and upload output does not yet clearly expose branch contribution. Database errors in confirmed-live-event persistence may propagate from the frame call and interrupt monitoring. Browser sampling configured at 16 FPS is unlikely to be sustainable with serial CPU pose and CNN inference; actual measurements are required before presenting a sustainable rate.

## Validation boundary

Automated tests, model smoke inference on available showcase clips, uploaded-video processing and static frontend checks can run locally. No physical webcam, camera permission, safe human activity, or live Dashboard/Alert History UI result is asserted by this report. Those require a browser and physical interaction. No database records will be deleted; automated persistence tests use isolated databases as provided by the existing suite.
