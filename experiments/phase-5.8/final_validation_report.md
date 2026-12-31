# Phase 5.8 final validation report

**Status:** implementation complete; automated checks and the ten-video upload benchmark completed. Manual camera/activity demonstration checks remain outstanding until the user performs the local browser procedure.

## Architecture and data flow

The existing React → FastAPI → isolated Python worker → SQLite architecture remains in place. The worker runs YOLO pose and Skeleton GRU on each accepted frame. It also runs the GuardianEye CNN-LSTM branch on a bounded checkpoint-defined clip. When both current model scores are available, the existing trained logistic meta fusion is used. During warmup or CNN failure, only the pose score contributes, and the response names that fallback. Event thresholds, temporal persistence, cadence resets, pose-coverage evidence gate and repetition guard are retained.

## Model integration

- Checkpoints: local GuardianEye `yolo11n-pose.pt`, `pose_skeleton_gru.pt`, `video_cnn_lstm.pt`; fusion coefficients from `fusion_meta.json`. Exact sizes and hashes are in `inspection_report.md`.
- CNN model / preprocessing: imported unchanged from the read-only reference implementation; checkpoint architecture, 16 frame clip, 8 FPS internal sampling, 112×112 RGB person crops, ImageNet mean/std, calibrated temperature and crop smoothing are checkpoint-defined.
- Fusion: trained logistic meta-model with intercept `-3.5956713028987255`, pose coefficient `3.366422531245168` and video coefficient `3.277748369218927`. It is applied only when both scores exist. No hand-authored fusion weights or retraining.
- Fallback: explicit pose-only during video warmup or load/inference unavailability. Branch names and fusion method are included in results.

## Performance

The script `scripts/benchmark_uploads.py` compares pose-only fallback and hybrid modes on the ten local showcase clips. Detailed measurements are in `benchmark_report.md`, `performance_results.csv`, `results/upload_test_results.csv` and `results/upload_benchmark.json`.

The Phase 5.8 hybrid clips usually processed at about 4.88–5.89 FPS; one clip had a 1,333-second latency anomaly. The pose-only fallback aggregate was 4.51 FPS. These rates are below the 16 FPS GRU target and 8 FPS CNN target, so live temporal cadence is at risk. Process working set was sampled up to about 373 MiB during the benchmark; CPU utilization and memory high-water mark were not measured. This is not a live-camera measurement. Browser capture/transmit FPS and end-to-end latency remain unmeasured.

## Activity, database and browser validation

- The 13 requested normal/controlled-fall scenarios are listed as `Not tested` in `activity_test_results.csv`. No physical fall or activity was performed.
- Backend persistence tests use isolated in-memory SQLite databases and passed. They verify event de-duplication and database persistence logic. The new database-error path catches/rolls back persistence errors while preserving inference response.
- The existing database was not deleted or modified by tests; its file was only inspected. A real confirmed alert’s appearance in the running Dashboard and Alert History was not manually verified.
- Camera permission, disconnection, refresh/navigation cleanup and visual live branch status require manual browser/device testing.

## Regression checks

| Check | Result |
|---|---|
| AI runtime `py_compile` | Passed |
| AI runtime compile and CPU integration suite | Passed, 17 tests; includes CNN checkpoint/CPU and uploaded clip score assertions |
| Backend unittest discovery | Passed, 18 tests; includes idempotent persistence and database-error continuation |
| Frontend `npm run lint` | Passed |
| Frontend `npm run build` | Passed (Vite 8.4.6) |
| Physical webcam / browser-to-visible-alert flow | Not tested in this environment |

## Run instructions (PowerShell, project root)

```powershell
Start-Process -WindowStyle Hidden -FilePath ".\backend\.venv\Scripts\python.exe" -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") -WorkingDirectory (Join-Path (Get-Location) "backend")
Set-Location .\frontend
npm run dev -- --host 127.0.0.1
```

Then open `http://127.0.0.1:5173`. Sign in using the existing local development account configured for the project; use the credentials present in the local environment rather than committing them. Allow browser camera access, start monitoring, verify branch/status/latency fields, stop, and inspect Dashboard and Alert History. Do not perform a fall simulation except on a soft surface with a spotter.

## Limitations

This is a prototype and not clinically validated. CNN-LSTM adds CPU load, and the existing measured pose-only throughput is already under the configured 16 FPS input target. Manual camera/browser/UI validation remains necessary. Ten showcase clips are a small curated set and cannot establish accuracy or generalization.
