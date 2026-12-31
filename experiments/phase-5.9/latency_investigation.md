# Phase 5.9 latency investigation

## Phase 5.8 evidence and scope

The prior hybrid upload run reported 1,333.351 seconds on `caucafall-s09-pick-up-object`, 0.13 sampled FPS and mean combined pose-path time of 7,560.61 ms. CNN call mean was 11.57 ms. Pose-only processed the same clip in 39.492 seconds at 4.47 FPS. The single aggregate field combined YOLO, pose result conversion, pose-window feature computation and GRU work, so Phase 5.8 did not identify the stall’s exact stage. The run had no per-frame timing, process CPU/RSS trace, decode timing or watchdog.

Relevant implementation findings:

- Worker uploads use `iter_sampled_frames` synchronously; no worker HTTP timeout applies to this direct benchmark call.
- YOLO tracking is reset at each video/session boundary and runs with `persist=True`; tracker state is not intentionally shared across the ten sequential videos.
- CNN input is a bounded 16-frame deque. `push()` performs crop/resize on every sampled frame, but CNN scoring is only repeated at the configured stride. Its Phase 5.8 mean was about 10 ms on ordinary clips.
- The clip uses normal timestamp sampling. No retry loop or network call exists in frame inference. The per-frame profile below records decode, YOLO model, pose conversion, feature, GRU preprocessing/model, CNN preprocessing/model, fusion, CPU and memory separately.

## Reproducibility runs

Run command:

```powershell
& ".\ai_runtime\.venv\Scripts\python.exe" ".\experiments\phase-5.9\scripts\profile_latency.py" --mode hybrid --max-seconds 180
```

The script records each completed sampled frame to a CSV and applies a 180-second child-process limit. A timeout is preserved as a status record, including the last completed frame; it is not converted into a successful run. A pose-only comparison uses `--mode pose-only`.

| Run | Mode | Wrapper/child time | Completed frames | Status | Artifact |
|---|---|---:|---:|---|---|
| 1 | Hybrid | 66.607 s wrapper | 176 | Completed, no timeout | `results/latency-hybrid-20261231-131417-6a0cfe.csv` |
| 2 | Hybrid, original pipe wrapper | 2,059.616 s wrapper; frame stage timings total about 45 s | 176 | All frames completed; wrapper timed out and waited after completion. Do not use wrapper wall time. | `results/latency-hybrid-20261231-131537-22c71d.csv` |
| 3 | Hybrid, fixed log-file wrapper | 46.675 s wrapper / 44.815 s child | 176 | Completed, no timeout | `results/latency-hybrid-20261231-141417-f3bd9d.csv` |
| 4 | Pose-only profiler attempt | 5,481 s wrapper | 0 | Timed out before metadata or a frame row; invalid comparison | `results/latency-pose-only-20261231-141556-54fcb0-status.json` |

The second-run 2,059-second wall duration was a **profiler harness teardown/pipe wait**, not a 2,059-second video pass: its child logged completion for all frames, while its 176 CSV rows show mean total frame time 253.99 ms and maximum 1,749.08 ms. The first wrapper used captured stdout/stderr pipes; it could wait beyond timeout after a process/descendant retained a pipe. The wrapper was changed to a log file plus process-tree termination. The third run then completed normally in 44.815 child seconds. One later pose-only profiler launch emitted no metadata or rows and is not evidence about model throughput; Phase 5.8’s direct pose-only benchmark remains the comparison.

The Phase 5.8 1,333.351-second measurement is **not reproduced** by two complete hybrid per-frame profiles. Both completed 176 sampled frames. Their recorded YOLO mean was 208.23 ms and 142.42 ms respectively; maximum YOLO frame time was 1,513.54 ms and 520.68 ms. No frame was near 1,333 seconds. The second profile’s completed frame rows also had a 1,731.68 ms maximum YOLO and 1,749.08 ms maximum total frame time. The original event may have been a system/measurement interruption, but because Phase 5.8 did not record per-frame timestamps and its benchmark process was direct, its cause cannot now be proven.

## Stage profile findings

These means are over 176 sampled inputs and include cold-start variation between two runs:

| Stage | Hybrid run 1 mean | Hybrid run 3 mean | Meaning |
|---|---:|---:|---|
| Frame decode | 2.27 ms | 1.77 ms | Not the bottleneck |
| YOLO model/tracker | 208.23 ms | 142.42 ms | Dominant cost; individual spikes reached 1.51 s and 0.52 s |
| Pose result conversion | 0.51 ms | 0.42 ms | Negligible |
| Pose feature extraction | 1.18 ms | 0.96 ms | Negligible |
| GRU window/input preparation | 10.52 ms | 8.29 ms | Small relative to YOLO |
| Skeleton GRU model | 12.71 ms | 10.19 ms | Small relative to YOLO |
| CNN crop/resize/buffer and tensor prep | 2.88 ms | 2.69 ms | Small relative to YOLO |
| CNN-LSTM model call | 9.28 ms | 6.17 ms | Mean per input frame; predictions run only at the checkpoint stride |
| Fusion + event decision | 0.79 ms | 0.69 ms | Negligible |
| Measured total frame work | 246.12 ms | 171.86 ms | About 4.1–5.8 FPS by reciprocal mean; full clip wall includes startup/loop overhead |

Run 1 process CPU was about 478% of one logical CPU; run 3 was about 637% (roughly 4.8–6.4 logical cores, or 60–80% of the eight logical CPUs). Both reported Torch intra-op threads = 1 and OpenCV threads = 1, so excessive Torch/OpenCV thread counts do not explain the slow rate. RSS maxima were about 448–450 MB and Windows peak working set about 450–452 MB (roughly 429–431 MiB). Memory was steady across the frame rows; this process measurement excludes the browser, backend and other machine processes.

The completed third run processed 176 / 10.95 seconds of media in 44.815 seconds including model startup (3.93 source-sampled FPS end to end). Its row mean total inference-stage work was 171.86 ms (5.82 FPS by reciprocal mean). Both figures are kept because end-to-end upload throughput includes startup and loop costs that the stage sum excludes.

The YOLO pose/tracker call is the measured bottleneck. CNN adds roughly 9–12 ms average per input frame, while decoding and fusion are each below 3 ms. The crop and 112-pixel resize are required by the CNN checkpoint; frame stacking and tensor normalization are also checkpoint semantics. No safe duplicate preprocessing or unnecessary model copy was found. Reducing input cadence, disabling tracking, changing image size, changing thread counts, or altering trained sequence semantics was not tested and is not proposed from this evidence.

## Existing worker log and memory errors

`backend/data/ai_runtime.log` contains two PyTorch CPU allocator errors during live frame requests (attempted allocations about 614,400 and 4,915,200 bytes), each followed by an HTTP 500; subsequent frame requests in the log returned 200. The log format has no timestamps that can correlate these errors to the Phase 5.8 upload anomaly. This is a separate confirmed memory-pressure risk, not proof of the 1,333-second cause. Current total/free system memory could not be read through Windows CIM in this environment (`Access denied`). The live procedure instructs the user to record Task Manager CPU/RAM during an actual camera run.

Run artifacts are written under `experiments/phase-5.9/results/`. Do not remove the Phase 5.8 outlier from its source benchmark/results.

## Current diagnosis and optimization decision

The exact Phase 5.8 stall is not reproducible in the two complete instrumented hybrid replays. The per-frame profiler isolates YOLO/tracking as the ordinary throughput bottleneck. Thread counts are already one; preprocessing, GRU, CNN and fusion do not justify a semantics-changing workaround. No application inference optimization was made. The historical PyTorch allocation failures show intermittent system memory pressure can affect live requests, but the old un-timestamped logs cannot tie that pressure to the upload anomaly.
