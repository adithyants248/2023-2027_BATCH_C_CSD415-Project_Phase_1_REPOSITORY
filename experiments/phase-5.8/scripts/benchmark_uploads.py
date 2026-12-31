"""Run the isolated worker on the ten local GuardianEye showcase clips.

This script reads GuardianEye assets and source only; it never writes there or
opens the Sookshma SQLite database. The pose baseline and hybrid worker run in
separate sequential runtime instances to avoid holding duplicate models.
"""
from __future__ import annotations

import csv
import gc
import json
import os
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[3]
GUARDIAN = Path(os.environ.get("SDAI_GUARDIANEYE_ROOT", "")).expanduser()
if not os.environ.get("SDAI_GUARDIANEYE_ROOT", "").strip():
    raise RuntimeError("Set SDAI_GUARDIANEYE_ROOT to the local GuardianEye checkout")
SHOWCASE = GUARDIAN / "data" / "manifests" / "showcase.csv"
VIDEOS = GUARDIAN / "data" / "processed" / "mp4"
OUTPUT = Path(__file__).resolve().parents[1] / "results"
sys.path.insert(0, str(PROJECT / "ai_runtime"))
sys.path.insert(0, str(GUARDIAN))


def manifest() -> list[dict]:
    with SHOWCASE.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def run_mode(items: list[dict], hybrid: bool) -> dict:
    from worker import InferenceRuntime
    from services.inference.config import load_config

    config = load_config(PROJECT / "ai_runtime" / "guardianeye.local.yaml")
    if not hybrid:
        config.video_classifier.checkpoint = str(OUTPUT / "intentionally-missing-video-checkpoint.pt")
    runtime = InferenceRuntime(config)
    mode = "hybrid" if runtime.models.video_classifier is not None else "pose_only_fallback"
    results = []
    run_start = time.perf_counter()
    for item in items:
        video = VIDEOS / f"{item['video_id']}.mp4"
        start = time.perf_counter()
        result = runtime.analyze_video(str(video), f"phase58-{mode}-{item['video_id']}", 0.70, 2.5)
        elapsed = time.perf_counter() - start
        results.append({
            "video": item["video_id"],
            "manifest_label": item["label"],
            "duration_seconds": result["duration_seconds"],
            "source_fps": result["source_fps"],
            "sampled_frames": result["processed_frames"],
            "pose_coverage": result["current_segment_valid_pose_coverage"],
            "pose_score": result["pose_score"],
            "cnn_lstm_score": result["video_score"],
            "fused_score": result["fused_score"],
            "fusion_method": result["fusion_method"],
            "contributing_branches": ";".join(result["contributing_branches"]),
            "event_state": result["last_event_state"],
            "label": result["label"],
            "confirmation": result["state"],
            "processing_seconds": round(elapsed, 3),
            "processing_fps": result["processing_fps"],
            "pose_mean_ms": result["branch_latency_ms"]["pose_mean"],
            "cnn_mean_ms": result["branch_latency_ms"]["video_mean"],
            "error": result.get("error"),
        })
    summary = {
        "mode": mode,
        "target_fps": runtime.models.sequence_model.sample_fps or config.sampling.target_fps,
        "checkpoint": runtime.models.video_classifier.version if runtime.models.video_classifier else None,
        "fusion_meta": str(config.fusion.meta_model_path),
        "runtime_seconds": round(time.perf_counter() - run_start, 3),
        "results": results,
    }
    runtime.models.pose_adapter.reset()
    del runtime
    gc.collect()
    return summary


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    items = manifest()
    for item in items:
        path = VIDEOS / f"{item['video_id']}.mp4"
        if not path.is_file():
            raise SystemExit(f"Showcase clip missing: {path}")
    summaries = [run_mode(items, hybrid=False), run_mode(items, hybrid=True)]
    (OUTPUT / "upload_benchmark.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    with (OUTPUT / "upload_test_results.csv").open("w", newline="", encoding="utf-8") as stream:
        rows = [{"mode": summary["mode"], **row} for summary in summaries for row in summary["results"]]
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {OUTPUT / 'upload_benchmark.json'} and {OUTPUT / 'upload_test_results.csv'}")


if __name__ == "__main__":
    main()
