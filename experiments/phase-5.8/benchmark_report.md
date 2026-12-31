# Phase 5.8 CPU upload benchmark

**Date:** 2026-12-31
**Device:** local Windows 11 development laptop; CPU-only inference
**Input:** ten GuardianEye showcase MP4s, 1,287 target-sampled frames per mode, 16 FPS configured. Available manifest labels are descriptive and not independent ground truth. No SQLite was opened.

## Aggregate throughput and branch latency

| Mode | Wall time | Frames | Aggregate throughput | Per-video throughput median | Pose branch mean (median clip mean) | CNN branch mean (median clip mean) |
|---|---:|---:|---:|---:|---:|---:|
| Pose-only fallback | 285.643 s | 1,287 | 4.51 FPS | 4.23 FPS | 217.45 ms (220.36 ms) | Not run |
| Hybrid | 1,539.464 s | 1,287 | 0.84 FPS | 5.32 FPS including one severe outlier; 5.45 FPS across the other nine clips | 908.07 ms (165.02 ms) | 10.20 ms (9.32 ms) |

The hybrid aggregate is dominated by `caucafall-s09-pick-up-object`: 1,333.351 seconds processing time, 0.13 FPS and 7,560.61 ms mean pose latency for that clip. The same clip took 39.492 seconds / 4.47 FPS in pose-only mode. The cause of this extreme isolated latency is unknown; do not treat the hybrid aggregate as a steady-state rate. The nine other hybrid clips ranged from 4.88 to 5.89 FPS, still far below the configured 16 FPS. Even pose-only fallback in this run aggregated 4.51 FPS. As the GRU expects 16 FPS and the CNN expects 8 FPS, these observed gaps exceed the worker cadence tolerance; a physical live session at these rates may repeatedly reset sequence state. Lower-rate model operation would change trained temporal semantics, so no such mode was invented.

CNN cost on ordinary clips was small relative to the YOLO pose branch (roughly 8–13 ms per input frame on average for the CNN call, including its preprocessing). The YOLO/pose branch dominates. CPU utilization was not recorded by the benchmark script. During the run, sampled process working-set readings reached about 392 MB (373 MiB); this is not a high-water peak and excludes the backend, browser and other applications. Phase 5.7 separately measured 436–460 MiB peak working set in its distinct runs.

## Per-video outcomes

The full values, including source FPS/duration, scores, branch contributions, event state and errors, are in `results/upload_test_results.csv` and `results/upload_benchmark.json`. Hybrid final labels matched the pose-only fallback on all ten clips: two Fall, three Normal, and five Uncertain. No Fall was emitted for the five available non-fall manifest labels. Three of the five fall-labeled clips remained Uncertain. CNN scores were produced on all ten; fusion did not change the final labels in this set. This reproduces the direction of Phase 5.7 results and is not an accuracy claim.

| Video | Manifest | Pose score | CNN score | Fused score | Final | Hybrid FPS |
|---|---|---:|---:|---:|---|---:|
| caucafall-s01-fall-backwards | Fall | 0.933 | 0.907 | 0.925 | Uncertain | 5.19 |
| caucafall-s09-fall-forward | Fall | 0.936 | 0.917 | 0.928 | Fall | 5.88 |
| caucafall-s01-fall-sitting | Fall | 0.906 | 0.929 | 0.929 | Uncertain | 5.68 |
| gmdcsa-s4-fall-03 | Fall | 0.931 | 0.882 | 0.917 | Fall | 5.16 |
| gmdcsa-s4-fall-06 | Fall | 0.915 | 0.912 | 0.922 | Uncertain | 5.45 |
| caucafall-s01-kneel | Non-fall | 0.282 | 0.660 | 0.660 | Normal | 4.88 |
| caucafall-s09-pick-up-object | Non-fall | 0.154 | 0.277 | 0.154 | Normal | 0.13 (latency anomaly) |
| caucafall-s01-sit-down | Non-fall | 0.910 | 0.082 | 0.417 | Uncertain | 5.15 |
| gmdcsa-s4-adl-16 | Non-fall | 0.147 | 0.852 | 0.392 | Normal | 5.88 |
| gmdcsa-s4-adl-06 | Non-fall | 0.893 | 0.906 | 0.914 | Uncertain | 5.89 |

The baseline mode is explicitly identified as pose-only fallback. Hybrid rows report `meta` fusion because both branches scored. The complete event transitions are not in this benchmark summary; worker uploads preserve those in their inference response.

## Live implication

This is an uploaded-video benchmark, not webcam FPS. The measured processing rate is insufficient to claim reliable 16 FPS live temporal inference on this machine. The frontend is sequential and bounded (at most one in-flight request), so it will not build an unbounded stale queue; however, actual browser capture/transmit FPS, dropped source frames, end-to-end latency and Dashboard/Alert History visual persistence were not measured without a physical browser session.
