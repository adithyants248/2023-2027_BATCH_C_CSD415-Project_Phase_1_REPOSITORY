"""Bounded, incremental profiler for the Phase 5.8 latency outlier.

Runs one clip in a child process so the parent can terminate it at a hard wall
limit. The worker implementation and GuardianEye source/checkpoints are read
only. A CSV row is flushed after every completed sampled frame.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[3]
GUARDIAN = Path(os.environ.get("SDAI_GUARDIANEYE_ROOT", "")).expanduser()
if not os.environ.get("SDAI_GUARDIANEYE_ROOT", "").strip():
    raise RuntimeError("Set SDAI_GUARDIANEYE_ROOT to the local GuardianEye checkout")
VIDEO = GUARDIAN / "data" / "processed" / "mp4" / "caucafall-s09-pick-up-object.mp4"
OUT = Path(__file__).resolve().parents[1] / "results"
FIELDS = [
    "frame", "timestamp_seconds", "decode_ms", "yolo_model_ms", "pose_conversion_ms",
    "feature_ms", "gru_preprocess_ms", "gru_model_ms", "video_total_ms",
    "video_preprocess_buffer_ms", "cnn_model_ms", "fusion_decision_ms", "total_ms",
    "process_cpu_percent_one_core", "process_rss_bytes", "process_peak_working_set_bytes",
    "pose_score", "cnn_score", "fused_score", "fusion_method", "event_state",
]


def child(path: Path, mode: str) -> int:
    run_started = time.perf_counter()
    import gc
    import cv2
    import psutil
    import numpy as np

    sys.path.insert(0, str(PROJECT / "ai_runtime"))
    sys.path.insert(0, str(GUARDIAN))
    from worker import InferenceRuntime
    from services.inference.config import load_config
    from services.inference.events import EventConfig, TemporalEventEngine
    from services.inference.features import PoseWindow, frame_features
    from services.inference.repetition import RepetitionDetector
    from services.inference.video_io import iter_sampled_frames, probe_video

    config = load_config(PROJECT / "ai_runtime" / "guardianeye.local.yaml")
    if mode == "pose-only":
        config.video_classifier.checkpoint = str(OUT / "missing-checkpoint-for-pose-baseline.pt")
    runtime = InferenceRuntime(config)
    if mode == "hybrid" and runtime.models.video_classifier is None:
        raise RuntimeError(f"Hybrid branch unavailable: {runtime.models.video_error}")

    process = psutil.Process()
    logical_cpus = max(1, psutil.cpu_count(logical=True) or 1)
    torch = runtime.models.sequence_model._torch
    device_info = {
        "mode": mode,
        "video": str(VIDEO),
        "source_fps": probe_video(VIDEO).fps,
        "target_fps": runtime.models.sequence_model.sample_fps,
        "logical_cpus": logical_cpus,
        "torch_threads": torch.get_num_threads(),
        "opencv_threads": cv2.getNumThreads(),
        "video_classifier_loaded": runtime.models.video_classifier is not None,
        "process_id": os.getpid(),
    }
    print(json.dumps({"type": "metadata", **device_info}), flush=True)

    model = runtime.models.sequence_model
    original_gru_predict = model.predict
    gru_model_elapsed = [0.0]

    def timed_gru_predict(sequence):
        started = time.perf_counter()
        value = original_gru_predict(sequence)
        gru_model_elapsed[0] += (time.perf_counter() - started) * 1000
        return value

    model.predict = timed_gru_predict
    classifier = runtime.models.video_classifier
    cnn_elapsed = [0.0]
    if classifier is not None:
        original_cnn_predict = classifier._predict

        def timed_cnn_predict():
            started = time.perf_counter()
            value = original_cnn_predict()
            cnn_elapsed[0] += (time.perf_counter() - started) * 1000
            return value

        classifier._predict = timed_cnn_predict

    pose_window = PoseWindow(config.pose.window_seconds)
    scorer = runtime.models.sequence_model
    from services.inference.pose_branch import SequencePoseScorer
    pose_scorer = SequencePoseScorer(scorer)
    fusion = runtime.models.video_classifier
    from services.inference.fusion import ScoreFusion
    fusion_engine = ScoreFusion(
        config.fusion.pose_weight,
        config.fusion.video_weight,
        Path(config.fusion.meta_model_path) if config.fusion.meta_model_path else None,
    )
    events = EventConfig(possible_threshold=0.7, candidate_threshold=0.7, persistence_seconds=2.5,
                         release_seconds=config.events.release_seconds, cooldown_seconds=config.events.cooldown_seconds)
    event_engine = TemporalEventEngine(events)
    repetition = RepetitionDetector(config.repetition)
    iterator = iter(iter_sampled_frames(VIDEO, float(scorer.sample_fps or config.sampling.target_fps)))
    previous_cpu = process.cpu_times().user + process.cpu_times().system
    previous_wall = time.perf_counter()
    rows = 0

    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        stream.flush()
        while True:
            decode_started = time.perf_counter()
            try:
                sampled = next(iterator)
            except StopIteration:
                break
            decode_ms = (time.perf_counter() - decode_started) * 1000
            total_started = time.perf_counter()
            gru_model_elapsed[0] = 0.0
            cnn_elapsed[0] = 0.0

            pose_started = time.perf_counter()
            pose = runtime.models.pose_adapter.infer(sampled.image, sampled.media_timestamp)
            pose_total_ms = (time.perf_counter() - pose_started) * 1000
            pose_conversion_ms = max(0.0, pose_total_ms - pose.inference_ms)

            feature_started = time.perf_counter()
            pose_window.push(frame_features(pose))
            features = pose_window.features()
            feature_ms = (time.perf_counter() - feature_started) * 1000

            gru_started = time.perf_counter()
            pose_score = pose_scorer.update(pose, features)
            gru_total_ms = (time.perf_counter() - gru_started) * 1000
            gru_model_ms = gru_model_elapsed[0]

            video_total_ms = 0.0
            video_score = None
            if classifier is not None:
                video_started = time.perf_counter()
                bbox = pose.person.bbox if pose.person is not None else None
                video_score = classifier.push(sampled.image, sampled.media_timestamp, bbox)
                video_total_ms = (time.perf_counter() - video_started) * 1000
            cnn_model_ms = cnn_elapsed[0]
            fusion_started = time.perf_counter()
            fused = fusion_engine.fuse(
                pose_score.score if pose_score else None,
                video_score.score if video_score else None,
            )
            decision = event_engine.update(fused.hybrid_score, sampled.media_timestamp,
                                           hold=repetition.update(pose))
            fusion_ms = (time.perf_counter() - fusion_started) * 1000
            total_ms = (time.perf_counter() - total_started) * 1000

            now_wall = time.perf_counter()
            now_cpu = process.cpu_times().user + process.cpu_times().system
            cpu_percent = 100 * (now_cpu - previous_cpu) / max(1e-6, now_wall - previous_wall)
            previous_cpu, previous_wall = now_cpu, now_wall
            memory = process.memory_info()
            peak = int(getattr(memory, "peak_wset", memory.rss))
            row = {
                "frame": sampled.index,
                "timestamp_seconds": round(sampled.media_timestamp, 6),
                "decode_ms": round(decode_ms, 3),
                "yolo_model_ms": round(pose.inference_ms, 3),
                "pose_conversion_ms": round(pose_conversion_ms, 3),
                "feature_ms": round(feature_ms, 3),
                "gru_preprocess_ms": round(max(0.0, gru_total_ms - gru_model_ms), 3),
                "gru_model_ms": round(gru_model_ms, 3),
                "video_total_ms": round(video_total_ms, 3),
                "video_preprocess_buffer_ms": round(max(0.0, video_total_ms - cnn_model_ms), 3),
                "cnn_model_ms": round(cnn_model_ms, 3),
                "fusion_decision_ms": round(fusion_ms, 3),
                "total_ms": round(total_ms, 3),
                "process_cpu_percent_one_core": round(cpu_percent, 1),
                "process_rss_bytes": int(memory.rss),
                "process_peak_working_set_bytes": peak,
                "pose_score": pose_score.score if pose_score else None,
                "cnn_score": video_score.score if video_score else None,
                "fused_score": fused.hybrid_score,
                "fusion_method": fused.method,
                "event_state": decision.state.value,
            }
            writer.writerow(row)
            stream.flush()
            rows += 1
            print(json.dumps({"type": "frame", **row}), flush=True)

    runtime.models.pose_adapter.reset()
    if classifier is not None:
        classifier.reset()
    gc.collect()
    print(json.dumps({"type": "complete", "frames": rows,
                      "child_wall_seconds": round(time.perf_counter() - run_started, 3)}), flush=True)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("hybrid", "pose-only"), default="hybrid")
    parser.add_argument("--max-seconds", type=float, default=180.0)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    output = args.output or OUT / f"latency-{args.mode}-{run_id}.csv"
    if args.child:
        raise SystemExit(child(output, args.mode))

    command = [sys.executable, "-u", str(Path(__file__).resolve()), "--child", "--mode", args.mode, "--output", str(output)]
    started = time.perf_counter()
    log_path = output.with_suffix(".log")
    with log_path.open("w", encoding="utf-8") as log_stream:
        child_process = subprocess.Popen(command, cwd=PROJECT, stdout=log_stream, stderr=subprocess.STDOUT)
        timed_out = False
        while child_process.poll() is None:
            if time.perf_counter() - started >= args.max_seconds:
                timed_out = True
                if os.name == "nt":
                    try:
                        subprocess.run(["taskkill", "/PID", str(child_process.pid), "/T", "/F"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
                    except (OSError, subprocess.TimeoutExpired):
                        child_process.kill()
                else:
                    child_process.kill()
                break
            time.sleep(0.25)
        try:
            child_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child_process.kill()
            child_process.wait(timeout=5)
    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    status = {
        "mode": args.mode,
        "video": str(VIDEO),
        "output_csv": str(output),
        "timeout_seconds": args.max_seconds,
        "wall_seconds": round(time.perf_counter() - started, 3),
        "timed_out": timed_out,
        "return_code": child_process.returncode,
        "metadata_and_final_event": [line for line in log_text.splitlines() if '"type": "metadata"' in line or '"type": "complete"' in line],
        "log_path": str(log_path),
        "log_tail": log_text[-4000:],
    }
    status_path = OUT / f"latency-{args.mode}-{run_id}-status.json"
    status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(json.dumps(status, indent=2))
    print(f"Incremental frame profile: {output}")
    print(f"Run status: {status_path}")


if __name__ == "__main__":
    main()
