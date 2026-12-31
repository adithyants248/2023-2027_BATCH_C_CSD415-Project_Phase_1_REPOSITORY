# Phase 5.7 - Controlled Fall Detection Architecture Comparison

**Status:** completed as an isolated local experiment. No existing application or GuardianEye source, model checkpoint, configuration file, database record, or Git state was modified. The only created artifacts are this report, the runner, and JSON results under this directory.

## Experiment setup

- Input set: ten local GuardianEye showcase clips listed in `E:/GuardianEye-Project/GuardianEye/data/manifests/showcase.csv`; five labeled Fall and five labeled Non-fall. The manifest labels are the available ground truth for this comparison, not independent clinical evaluation labels.
- Configurations: GuardianEye pose-only; GuardianEye CNN-LSTM-only (YOLO is still used for its trained person-crop preprocessing); GuardianEye full fusion; and the current Sookshma pose-only upload runtime.
- All used the same GuardianEye timestamp-based source sampling at target 16 FPS. Source timestamps were retained. The CNN-LSTM branch applies its checkpoint-defined internal sampling (8 FPS, 16-frame/2-second clips) to those common sampled frames.
- Controlled temporal settings: score threshold 0.70 and persistence 2.5 seconds. These were supplied in memory for each run; no config file was edited. Guardian repetition guard and fusion logic remained enabled. Per-video model, tracker, sequence, crop and event state was reset.
- CPU only, local checkpoints, no network access or package installation. Every mode ran in a fresh subprocess. Sookshma inference used the existing `InferenceRuntime.analyze_video` directly and did not connect to FastAPI or SQLite.
- A shared final-label rule was used for comparison: Fall after an ALERTED event; Normal when sufficiently observed with no candidate; otherwise Uncertain. Minimum valid-pose coverage was 75%, consistently applied as an evidence sufficiency gate. Model scores are scores, not clinical probabilities.

## Results by video

| Video (manifest label) | Source FPS / sampled | Valid pose | Guardian pose (score; windows) | CNN-LSTM only (score; windows) | Guardian fusion (score; pose/CNN windows) | Sookshma pose (score; windows) |
|---|---:|---:|---|---|---|---|
| `caucafall-s01-fall-backwards` (Fall) | 20 / 100 | 100/100 (100.0%) | Uncertain (0.933; 85 windows) | Uncertain (0.907; 9 windows) | Uncertain (0.925; 85/9) | Uncertain (0.933; 85 windows) |
| `caucafall-s09-fall-forward` (Fall) | 20 / 118 | 104/118 (88.1%) | Fall (0.936; 89 windows) | Uncertain (0.917; 12 windows) | Fall (0.928; 89/12) | Fall (0.936; 89 windows) |
| `caucafall-s01-fall-sitting` (Fall) | 20 / 145 | 71/145 (49.0%) | Uncertain (0.906; 56 windows) | Uncertain (0.929; 15 windows) | Uncertain (0.929; 56/15) | Uncertain (0.906; 56 windows) |
| `gmdcsa-s4-fall-03` (Fall) | 29.8261 / 107 | 100/107 (93.5%) | Fall (0.931; 91 windows) | Fall (0.882; 77 windows) | Fall (0.917; 91/77) | Fall (0.931; 91 windows) |
| `gmdcsa-s4-fall-06` (Fall) | 29.855 / 98 | 77/98 (78.6%) | Uncertain (0.915; 62 windows) | Fall (0.912; 68 windows) | Uncertain (0.922; 62/68) | Uncertain (0.915; 62 windows) |
| `caucafall-s01-kneel` (Normal) | 20 / 175 | 143/175 (81.7%) | Normal (0.282; 128 windows) | Normal (0.660; 19 windows) | Normal (0.660; 128/19) | Normal (0.282; 128 windows) |
| `caucafall-s09-pick-up-object` (Normal) | 20 / 176 | 176/176 (100.0%) | Normal (0.154; 161 windows) | Normal (0.277; 19 windows) | Normal (0.154; 161/19) | Normal (0.154; 161 windows) |
| `caucafall-s01-sit-down` (Normal) | 20 / 149 | 105/149 (70.5%) | Uncertain (0.910; 95 windows) | Uncertain (0.082; 15 windows) | Uncertain (0.417; 95/15) | Uncertain (0.910; 95 windows) |
| `gmdcsa-s4-adl-16` (Normal) | 29.8421 / 114 | 114/114 (100.0%) | Normal (0.147; 99 windows) | Fall (0.852; 84 windows) | Normal (0.392; 99/84) | Normal (0.147; 99 windows) |
| `gmdcsa-s4-adl-06` (Normal) | 29.7981 / 105 | 95/105 (90.5%) | Uncertain (0.893; 80 windows) | Fall (0.906; 75 windows) | Uncertain (0.914; 80/75) | Uncertain (0.893; 80 windows) |

The complete score timelines, timestamps, transition sequences, coverage, window counts, errors and per-video performance measurements are in the four JSON files in `results/`. A dash means that branch did not produce a score. CNN-only still reports pose coverage because the video model uses YOLO detections to crop the person; pose GRU scores are not used in that mode.

## Video-by-video event observations

- **caucafall-s01-fall-backwards** (Fall): pose not confirmed; ended in FALL_CANDIDATE; CNN-only not confirmed; ended in FALL_CANDIDATE; fusion not confirmed; ended in FALL_CANDIDATE; Sookshma pose not confirmed; ended in FALL_CANDIDATE. Pose coverage was 100.0%; sampled 100 frames from 20 FPS source video. Peak branch scores: pose 0.933, CNN 0.907, fused 0.925.
- **caucafall-s09-fall-forward** (Fall): pose confirmed at 5.90s; CNN-only not confirmed; ended in FALL_CANDIDATE; fusion confirmed at 6.15s; Sookshma pose confirmed at 5.90s. Pose coverage was 88.1%; sampled 118 frames from 20 FPS source video. Peak branch scores: pose 0.936, CNN 0.917, fused 0.928.
- **caucafall-s01-fall-sitting** (Fall): pose not confirmed; ended in IDLE; CNN-only confirmed at 8.35s; fusion confirmed at 8.35s; Sookshma pose not confirmed; ended in IDLE. Pose coverage was 49.0%; sampled 145 frames from 20 FPS source video. Peak branch scores: pose 0.906, CNN 0.929, fused 0.929.
- **gmdcsa-s4-fall-03** (Fall): pose confirmed at 5.33s; CNN-only confirmed at 5.40s; fusion confirmed at 5.33s; Sookshma pose confirmed at 5.33s. Pose coverage was 93.5%; sampled 107 frames from 29.8261 FPS source video. Peak branch scores: pose 0.931, CNN 0.882, fused 0.917.
- **gmdcsa-s4-fall-06** (Fall): pose not confirmed; ended in POSSIBLE_EVENT; CNN-only confirmed at 4.89s; fusion not confirmed; ended in FALL_CANDIDATE; Sookshma pose not confirmed; ended in POSSIBLE_EVENT. Pose coverage was 78.6%; sampled 98 frames from 29.855 FPS source video. Peak branch scores: pose 0.915, CNN 0.912, fused 0.922.
- **caucafall-s01-kneel** (Normal): pose not confirmed; ended in IDLE; CNN-only not confirmed; ended in IDLE; fusion not confirmed; ended in IDLE; Sookshma pose not confirmed; ended in IDLE. Pose coverage was 81.7%; sampled 175 frames from 20 FPS source video. Peak branch scores: pose 0.282, CNN 0.660, fused 0.660.
- **caucafall-s09-pick-up-object** (Normal): pose not confirmed; ended in IDLE; CNN-only not confirmed; ended in IDLE; fusion not confirmed; ended in IDLE; Sookshma pose not confirmed; ended in IDLE. Pose coverage was 100.0%; sampled 176 frames from 20 FPS source video. Peak branch scores: pose 0.154, CNN 0.277, fused 0.154.
- **caucafall-s01-sit-down** (Normal): pose not confirmed; ended in IDLE; CNN-only not confirmed; ended in IDLE; fusion not confirmed; ended in IDLE; Sookshma pose not confirmed; ended in IDLE. Pose coverage was 70.5%; sampled 149 frames from 20 FPS source video. Peak branch scores: pose 0.910, CNN 0.082, fused 0.417.
- **gmdcsa-s4-adl-16** (Normal): pose not confirmed; ended in IDLE; CNN-only confirmed at 5.90s; fusion not confirmed; ended in IDLE; Sookshma pose not confirmed; ended in IDLE. Pose coverage was 100.0%; sampled 114 frames from 29.8421 FPS source video. Peak branch scores: pose 0.147, CNN 0.852, fused 0.392.
- **gmdcsa-s4-adl-06** (Normal): pose not confirmed; ended in POSSIBLE_EVENT; CNN-only confirmed at 4.40s; fusion not confirmed; ended in FALL_CANDIDATE; Sookshma pose not confirmed; ended in POSSIBLE_EVENT. Pose coverage was 90.5%; sampled 105 frames from 29.7981 FPS source video. Peak branch scores: pose 0.893, CNN 0.906, fused 0.914.

## Aggregate observations

- GuardianEye pose-only and Sookshma pose-only produced the same final classification for all ten clips and the same peak GRU scores. This supports that the baseline comparison is using the same pose scoring behavior on this set.
- **Fall-labeled clips:** pose-only, fusion, and Sookshma each confirmed 2/5; each left 3/5 Uncertain. CNN-only confirmed 2/5 as well, but a different pair; its remaining three were Uncertain.
- **Non-fall clips:** pose-only, fusion, and Sookshma each classified 3/5 Normal and left 2/5 Uncertain; none produced a final Fall. CNN-only classified 2/5 Normal, left 1/5 Uncertain, and produced 2/5 final Falls (false positives against the manifest labels).
- CNN-only had high peaks on two hard negatives: `gmdcsa-s4-adl-16` (lying down, 0.852) and `gmdcsa-s4-adl-06` (push-ups, 0.906). The full-fusion configured meta/score combination suppressed these into Normal and Uncertain respectively. Fusion did not improve the final classification over pose-only across this set.
- CNN-only did confirm `gmdcsa-s4-fall-06`, which pose-only and fusion left Uncertain; however it left the forward-fall clip Uncertain, which pose-only and fusion confirmed. This is a tradeoff, not a net gain in confirmed falls here.
- `caucafall-s01-fall-sitting` had only 48.97% valid pose coverage. CNN-only reached an ALERTED event, but the shared 75% evidence gate made the final result Uncertain. This is why the branch event state and final classification must be reported separately.
- Backward fall remained a candidate at clip end for pose, CNN-only and fusion. Its high peak alone did not satisfy persistence. This experiment does not treat that as a confirmed fall.
- Score peaks alone were not enough to predict outcomes: temporal persistence, intermittent score evidence and pose coverage changed the final label.

## CPU and memory

| Configuration | Total sampled frames | Sum per-video processing time | Effective throughput | Peak process working set | Confirmed Fall / Normal / Uncertain |
|---|---:|---:|---:|---:|---|
| guardian_pose | 1287 | 128.8s | 9.99 sampled frames/s | 436.4 MiB | 2 / 3 / 5 |
| guardian_cnn | 1287 | 115.5s | 11.15 sampled frames/s | 456.1 MiB | 4 / 2 / 4 |
| guardian_fusion | 1287 | 117.0s | 11.00 sampled frames/s | 460.0 MiB | 2 / 3 / 5 |
| sookshma_pose | 1287 | 110.4s | 11.65 sampled frames/s | 441.7 MiB | 2 / 3 / 5 |

The measured throughput was below the 16 FPS input cadence in all four full-clip passes (about 10.0 to 11.7 sampled frames/s when summing per-video processing). This is an offline benchmark on the development laptop and does not prove a live camera rate; it does show that CPU headroom is limited. Process peak working set was about 436 to 460 MiB. Concurrent application services and Windows memory use are outside these process figures.

## Native application settings (separate from controlled comparison)

- **GuardianEye config:** 16 FPS pose/source target; the video checkpoint internally samples at 8 FPS with 16-frame clips. Its configured event values are `possible_threshold=0.70`, `candidate_threshold=0.80`, and `persistence_seconds=0.25`; its repetitive-motion guard is enabled. Those native values were not used as the controlled event settings: for comparability, the experiment overrode possible and candidate thresholds to 0.70 and persistence to 2.5 seconds in memory.
- **Sookshma native setting:** the existing read-only detection setting is threshold 0.70 and verification 2.5 seconds (the application default). The runtime also uses its 75% valid-pose sufficiency rule. The database was opened read-only to inspect this setting and no records were changed.

## Is CNN-LSTM an improvement?

Not on this controlled ten-video sample. CNN-only did not increase the number of confirmed falls over pose-only (2/5), and it introduced two confirmed false positives on the available non-fall labels. Full fusion preserved pose-only final labels on all ten videos: it suppressed some CNN-only false positives, but did not resolve any additional Uncertain clips overall. The branch produced useful complementary evidence on one fall clip, while conflicting with the pose branch on hard negatives.

**Recommendation:** do not integrate CNN-LSTM into the production upload/live path on the strength of this comparison. Keep the current pose-only Phase 5 implementation as baseline. If you continue, evaluate the existing fusion configuration on a larger, held-out, subject-independent set with varied camera angles, fall directions, occlusion and longer clips. Report sensitivity, false alarms per hour, Uncertain rate, calibration and throughput, and preserve the existing thresholds until that evaluation supports a change.

## Risks and limitations

- Only ten curated showcase clips were available. Counts are descriptive and too small for claims about real-world accuracy or clinical suitability.
- Several Normal clips are difficult negatives (kneeling, bending, sitting, lying down, push-ups); the manifest may share development history with GuardianEye model configuration and therefore is not an independent test set.
- All runs used one local machine and CPU. Memory measurements are process-level peak working-set readings repeated in each per-video record; they are not per-clip incremental allocations. They exclude other processes and do not represent total system memory demand.
- The controlled final label adds a common 75% pose-coverage gate. CNN-only still needs YOLO crops and this common evidence gate, so it is not an image-only standalone camera pipeline.
- The Sookshma pipeline has no CNN branch, so its CNN score is correctly absent. Uploaded video and live monitoring were not separately benchmarked here; only the current upload `analyze_video` path was run.
- Scores are model outputs, not calibrated probabilities. No thresholds were optimized, and no performance claim is made.

## Artifacts and reproducibility

- `run_comparison.py` - isolated experiment runner; imports GuardianEye and Sookshma runtime code without editing them.
- `results/guardian_pose.json`, `results/guardian_cnn.json`, `results/guardian_fusion.json`, `results/sookshma_pose.json` - full per-video diagnostics, score timelines, transitions and performance values.
- `results/results.json` - combined machine-readable result set.
- Run from the Sookshma root with: `& ".\ai_runtime\.venv\Scripts\python.exe" ".\experiments\phase-5.7\run_comparison.py"`.
- Dependencies and checkpoints were already present locally; the runner did not install packages or access the network.

**No application files, GuardianEye files, checkpoints, database records, Git branch or commit history were changed.**
