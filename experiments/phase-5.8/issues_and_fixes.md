# Phase 5.8 issues and fixes

- **CNN-LSTM not connected to the Sookshma worker:** the existing worker loaded YOLO and GRU only. Added the local reference branch, checkpoint-defined preprocessing and one fitted-meta fusion path.
- **No score provenance in live response:** added separate pose, video and fused scores, method, contributing branches, video warmup/availability state and branch latency.
- **Frontend described all monitoring as pose-only:** dashboard monitoring text now shows branch state and measured capture, sent, worker and round-trip values when a browser session is run.
- **Database persistence exception could fail the current frame request:** confirmed-event persistence now rolls back and reports `database_unavailable`; inference continues. The event is not falsely reported as saved.
- **Performance headroom:** Phase 5.7 measured pose-only CPU throughput around 10–12 sampled FPS, below the configured 16 FPS. The new branch has higher per-frame work and may lower live throughput further. The 16 FPS target has not been silently lowered; actual benchmark measurements are in the generated results when the run completes.
- **Manual validation remains outstanding:** no webcam/browser physical interaction occurred in this execution. Activity scenarios are explicitly marked Not tested in `activity_test_results.csv`.
