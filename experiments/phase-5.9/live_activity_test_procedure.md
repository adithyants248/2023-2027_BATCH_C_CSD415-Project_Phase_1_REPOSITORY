# Phase 5.9 live activity and alert validation procedure

**Run only on the local laptop.** The application is an academic prototype, not a medical alarm system. Use a consenting adult volunteer, a spotter, ample space, and normal slow movements. Do not jump, fall from height, throw yourself down, or stage a fall on a hard floor. Prefer prerecorded fall footage for directional fall cases. If a person simulation is used, use a mattress or soft gym mat and rehearse getting down and up safely before recording.

## Start and establish a baseline

1. Start the backend and frontend using the PowerShell commands in `final_validation_report.md`; sign in with the existing local development account.
2. In Settings, record the threshold, verification interval, and save-history setting. Keep their current values unchanged for the run (expected defaults are 0.70 and 2.5 seconds).
3. Open Live Monitoring, allow camera permission, verify the live preview and skeleton overlay, then start monitoring.
4. Let the camera show an empty scene for 10 seconds, then stand in view for 10 seconds.
5. Record the page’s camera FPS, sent FPS, backend receive FPS/frame count, worker input cadence, AI capacity FPS, source frames not transmitted, browser-reported dropped frames, failed requests, pose/CNN latency, round-trip latency, branch names, last timestamp gap and frame count. Observe backend and worker CPU/RAM in Task Manager; if using `Get-Process`, identify the backend and `ai_runtime\worker.py` processes and record time and working set. Do not report configured FPS as measured FPS.
6. Confirm score state distinguishes warmup from active CNN scoring. If the worker reports cadence reset or sequence scores remain absent, record that as a limitation and stop interpreting it as a normal result.

## Normal activity trials

For each row, keep the whole body visible, hold the camera position and perform the activity for 10–15 seconds. Wait 10 seconds at neutral between trials. Capture scores, branches, event-state transitions, confirmation delay and any alert. Do each activity once first; repeat a surprising result once only after returning to neutral.

| Activity | Expected result | Actual result | Pose score | CNN score | Fused score/method | Final state | Confirmation time | Alert generated | Notes |
|---|---|---|---:|---:|---|---|---:|---|---|
| Standing still | Normal | Pending | | | | | | | |
| Walking in view | Normal | Pending | | | | | | | |
| Sitting down normally | Normal | Pending | | | | | | | |
| Standing up from a chair | Normal | Pending | | | | | | | |
| Sitting for 30 seconds | Normal | Pending | | | | | | | |
| Lying down normally on a bed/mat | Normal or Uncertain | Pending | | | | | | | |
| Bending to reach an object | Normal or Uncertain | Pending | | | | | | | |
| Picking up an object | Normal | Pending | | | | | | | |
| Turning around | Normal | Pending | | | | | | | |
| Walk out of and back into view | Uncertain while absent; no fall alert | Pending | | | | | | | |

## Fall evidence trials

First use prerecorded forward, backward and sideways fall clips through Video Analysis. Record source filename, duration, observed cadence, pose coverage, both model scores, fusion method, event state, result and processing time. Treat the dataset filename/manifest label as the available label, not independent ground truth.

For a human controlled simulation, use only a mattress or thick mat, a spotter, a clear area and a slow rehearsed lowering motion. Do not attempt a realistic impact. Stop if there is any pain, dizziness or uncertainty. Never use a chair, stair, raised surface or hard floor to stage a fall.

| Scenario | Expected result | Actual result | Pose score | CNN score | Fused score/method | Final state | Confirmation time | Alert generated | Notes |
|---|---|---|---:|---:|---|---|---:|---|---|
| Prerecorded forward fall | Possible/candidate then confirmed or Uncertain | Pending | | | | | | | |
| Prerecorded backward fall | Possible/candidate then confirmed or Uncertain | Pending | | | | | | | |
| Prerecorded sideways fall | Possible/candidate then confirmed or Uncertain | Pending | | | | | | | |
| Optional safe staged lowering, soft surface + spotter | Possible/candidate then confirmed or Uncertain | Pending | | | | | | | |

Do not call an uncertain result a detection. A high score without temporal confirmation is not a confirmed fall. Do not calculate an accuracy rate from this small manual set.

## Persistence and duplicate checks

1. Before a confirmed test, note the current Dashboard fall count and the newest Alert History event and timestamp. Do not delete or edit existing rows.
2. Trigger one event using prerecorded footage. Record the worker incident ID/session ID from the network response if accessible, and note the confirmation timestamp.
3. Verify one new analysis/history item and, when save-history is enabled, one alert appears. Confirm source is the current live session, displayed timestamps are consistent with the confirmation, and both Dashboard and Alert History show the same event.
4. Allow several additional frames after confirmation and verify the same incident does not create duplicate rows. A later distinct event may create a separate row.
5. Repeat with save-history disabled only if desired: the analysis may be saved while Alert History is intentionally not updated. Restore the original setting after recording.
6. Never alter the database directly during this procedure. If a database error appears, record the worker response and verify monitoring continues; do not claim the alert was persisted.

## Cleanup and restart checks

1. Stop Monitoring and verify the camera preview stops. In browser devtools, confirm the video stream is detached and camera tracks have `readyState: ended` (or the camera indicator turns off).
2. Start again, verify a new session begins with a fresh sequence warmup, and confirm no old pose/CNN score or event state carries over.
3. Stop while a frame request is in flight; verify transmission stops and the API reports/stops the owned session cleanly.
4. Test camera permission denial by revoking permission in browser settings, attempt start, then restore permission. Verify no backend session remains after the failed start.
5. With consent, disconnect/reconnect the camera or close the tab. Verify the camera indicator goes off and a later session can start. Record any stale session or worker failure; do not call cleanup passed if only a UI button changed.
6. Confirm worker health returns and a new session processes frames after restart. Do not kill or reset the worker unless recording the failure state.

## Result classification

Use `Correct`, `False positive`, `Missed detection`, `Uncertain`, or `Not tested`. A normal action producing a confirmed alert is a false positive. A fall scenario ending Normal after sufficient valid evidence is a missed detection. Insufficient cadence, missing person evidence or unresolved event state is Uncertain. Preserve failed and ambiguous trials in the table.
