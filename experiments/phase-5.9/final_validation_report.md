# Phase 5.9 final validation report

## Automated work completed

- Phase 5.8 hybrid implementation was inspected; no duplicate integration was performed.
- A per-frame profiler was added. It separates decode, YOLO, pose conversion, feature extraction, GRU input work/model call, CNN input/buffer/model call, fusion, total processing, CPU time and memory. It does not change model cadence, weights or thread counts.
- Two full hybrid profiler runs completed. The 1,333-second Phase 5.8 clip stall did not recur; stage results and two profiler harness failures are explained in `latency_investigation.md`.
- Safe activity, alert-persistence and cleanup procedures are prepared in `live_activity_test_procedure.md`.

## Existing Phase 5.8 automated results

The latest full automated run completed 17 AI runtime tests, 19 backend tests, frontend lint and frontend production build. The ten-video offline benchmark completed for pose-only and hybrid paths and is documented in `../phase-5.8/benchmark_report.md`. Hybrid produced both branch scores on all ten clips and the same final labels as pose-only. The severe 1,333-second pickup-object outlier remains included.

The profiler found YOLO/tracking dominated normal frame time (142–208 ms average across the two complete hybrid runs). CNN averaged 6–9 ms per input frame; GRU averaged 10–13 ms; fusion averaged below 1 ms. Torch and OpenCV were each configured to one thread. Hybrid inference still does not sustain the trained 16 FPS GRU cadence or 8 FPS CNN cadence. A separate pose-only profiler launch did not emit metadata or frame data and is excluded; the Phase 5.8 pose-only benchmark is used for comparison.

The existing worker log also contains two historical PyTorch CPU allocator failures that produced HTTP 500 frame responses; later requests succeeded. Their timestamps are absent, so they cannot be tied to the upload stall. Total/free system memory was unavailable through CIM. Measured worker RSS was about 448–450 MB in the profiles.

## Manual webcam and activity status

- **Completed:** none.
- **Pending:** physical browser camera capture/transmit FPS, backend receive cadence, end-to-end delay, timestamp gaps, dropped frames, live CPU/RAM, login-to-dashboard-to-alert visibility, normal activities, safe controlled fall evidence, camera denial/disconnect/navigation cleanup and stop/restart reset.
- Procedure: `live_activity_test_procedure.md`.

The live page now shows capture FPS, successful-send FPS, backend receive FPS/frame count, worker input cadence, per-frame AI capacity, source frames not transmitted, browser-reported dropped frames, failed requests, branch latency, browser round-trip time and timestamp gap. These counters have not been observed in a real webcam session.

## Defects and limitations

- Confirmed measured limitation: Phase 5.8 hybrid throughput was generally about 5 FPS on nine clips, below the trained 16 FPS GRU and 8 FPS CNN input rates; one clip took 1,333.351 seconds. The exact stall was not reproduced in two complete instrumented replays. YOLO/tracking is the ordinary throughput bottleneck.
- Confirmed separate risk: prior worker log contains two CPU allocation failures; current system free memory could not be measured.
- The browser uses a sequential request loop, which bounds in-flight frames and avoids stale unbounded queues. It does not make the CPU model meet its trained cadence.
- No app-level performance optimization is justified until the new stage timings identify a bottleneck. Do not report live monitoring as validated until the actual camera procedure is completed.
- Showcase results are small and curated; no accuracy claim is made.

## Git and data

No commit or push was made. GuardianEye source and checkpoint files were not modified. Existing Sookshma database records were not deleted. Phase 5.8 reports/results remain intact; Phase 5.9 scripts and reports are separate.
