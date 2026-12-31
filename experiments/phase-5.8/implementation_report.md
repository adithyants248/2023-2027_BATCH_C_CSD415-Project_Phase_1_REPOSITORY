# Phase 5.8 implementation report

## Architecture and data flow

The existing authenticated browser and FastAPI paths are retained. Uploaded video and browser JPEG frames reach the isolated worker. Each sampled frame is analyzed by the existing YOLO pose adapter and Skeleton GRU. In parallel, the worker sends the original BGR image and selected person's normalized bounding box to GuardianEye's existing `TemporalVideoClassifier`. That branch performs the checkpoint-defined smoothed person crop, RGB resize to 112×112, ImageNet normalization, 16-frame sequence at 8 FPS and temperature-scaled sigmoid. The CNN returns a window score after warmup and at its configured four-input-frame stride.

The existing GuardianEye `ScoreFusion` reads the local trained `fusion_meta.json`. It applies the logistic meta coefficients only when both current branch scores are available. If the CNN is loading its first sequence or unavailable, the existing ScoreFusion behavior renormalizes to the available pose score and reports `weighted` / `pose`; it does not invent a hybrid score. Event temporal verification and the configured 0.70 threshold / 2.5-second persistence are unchanged. Uploads retain the 75% current-segment pose-evidence gate.

The worker creates one CNN model per process and reuses it. Its clip buffer is bounded to the checkpoint's 16 frames. The worker allows one active inference session because YOLO tracking is shared; it resets tracker, GRU, CNN crop/clip and temporal event state at session boundaries and timestamp gaps.

## Files changed

- `ai_runtime/guardianeye.local.yaml`: local video checkpoint, CPU device, stride and fitted meta-fusion configuration.
- `ai_runtime/worker.py`: loads the optional CNN branch once, performs branch inference and calibrated fusion, resets session state, reports branch status/contributions/latency, aggregates uploaded-video branch diagnostics and identifies pose-only fallback.
- `backend/app/schemas.py`: exposes hybrid branch and timing fields through monitoring responses.
- `backend/app/services/analysis.py`: records honest model labels and branch context for uploaded inference.
- `backend/app/services/live_monitoring.py`: saves branch diagnostics with confirmed incidents and catches database write errors so inference can continue.
- `frontend/src/pages/LiveMonitoringPage.jsx`: displays branch scores, fusion method/contributors, separate browser capture/transmission/worker cadence, inference latency and database persistence status.
- `ai_runtime/test_worker.py`: checks CPU checkpoint loading and actual CNN-LSTM output on the existing local upload clip.
- `experiments/phase-5.8/`: inspection, benchmark runner, activity checklist and reports.

## Model resources and fallback

The local files and hashes are listed in `inspection_report.md`. GuardianEye implementation and checkpoints are read-only. CPU inference is configured. If video initialization fails, health reports `unavailable_pose_only_fallback` and its reason; upload/live results list pose-only contributions. If CNN is only warming up, branch status is `collecting_sequence`, and the score is not labeled hybrid. The existing pose path remains operational.

## Known implementation boundary

The worker's processing FPS and per-frame branch inference latencies are automated. Browser counters are now exposed but remain unmeasured until a real camera session. Browser-to-FastAPI-to-worker-to-SQLite-to-Dashboard/Alert History visual validation, camera permissions/disconnect/refresh, activity trials and physical fall simulations require manual interaction. No such results are claimed here.
