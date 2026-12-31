"""Isolated Phase 5.7 architecture comparison; never imports app startup or DB."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
GUARDIAN = Path(os.environ.get("SDAI_GUARDIANEYE_ROOT", "")).expanduser()
if not os.environ.get("SDAI_GUARDIANEYE_ROOT", "").strip():
    raise RuntimeError("Set SDAI_GUARDIANEYE_ROOT to the local GuardianEye checkout")
VIDEOS = GUARDIAN / "data" / "processed" / "mp4"
SHOWCASE = GUARDIAN / "data" / "manifests" / "showcase.csv"
CONFIG = GUARDIAN / "configs" / "guardianeye.yaml"
OUT = Path(__file__).resolve().parent / "results"
COMMON_THRESHOLD = 0.7
COMMON_PERSISTENCE_SECONDS = 2.5
MODES = ("guardian_pose", "guardian_cnn", "guardian_fusion", "sookshma_pose")


def video_manifest() -> list[dict]:
    with SHOWCASE.open(newline="", encoding="utf-8-sig") as stream:
        items = list(csv.DictReader(stream))
    return [
        {"video_id": item["video_id"], "label": "Fall" if item["label"] == "Fall" else "Normal",
         "path": str(VIDEOS / f"{item['video_id']}.mp4"), "source_label": item["label"], "why": item["why"]}
        for item in items
    ]


def peak_rss_bytes() -> int:
    try:
        import psutil
        info = psutil.Process().memory_info()
        return int(getattr(info, "peak_wset", info.rss))
    except Exception:
        return 0


def guardian_mode(mode: str, items: list[dict]) -> dict:
    sys.path.insert(0, str(GUARDIAN))
    import numpy as np
    from services.inference.config import load_config, resolve_device, resolve_path
    from services.inference.events import EventConfig, EventState, TemporalEventEngine
    from services.inference.features import PoseWindow, frame_features
    from services.inference.fusion import ScoreFusion
    from services.inference.pose import YoloPoseAdapter
    from services.inference.pose_branch import SequenceModel, SequencePoseScorer
    from services.inference.repetition import RepetitionDetector
    from services.inference.video_branch import TemporalVideoClassifier
    from services.inference.video_io import iter_sampled_frames, probe_video

    cfg = load_config(CONFIG)
    cfg.pose.device = "cpu"
    cfg.video_classifier.device = "cpu"
    cfg.events = cfg.events.model_copy(update={
        "possible_threshold": COMMON_THRESHOLD,
        "candidate_threshold": COMMON_THRESHOLD,
        "persistence_seconds": COMMON_PERSISTENCE_SECONDS,
    })
    target_fps = float(cfg.sampling.target_fps)
    need_pose = mode != "guardian_cnn"
    need_video = mode in {"guardian_cnn", "guardian_fusion"}
    adapter = YoloPoseAdapter(cfg.pose) if (need_pose or need_video) else None
    if adapter:
        adapter.load()
    seq_model = None
    if need_pose:
        seq_model = SequenceModel(resolve_path(cfg.pose.sequence_model_path), resolve_device("cpu"))
    video_clf = None
    if need_video:
        video_clf = TemporalVideoClassifier(resolve_path(cfg.video_classifier.checkpoint), "cpu", cfg.video_classifier.stride_frames)
    if mode == "guardian_pose":
        fusion = ScoreFusion(1.0, 0.0)
    elif mode == "guardian_cnn":
        fusion = ScoreFusion(0.0, 1.0)
    else:
        fusion = ScoreFusion(cfg.fusion.pose_weight, cfg.fusion.video_weight,
                             resolve_path(cfg.fusion.meta_model_path) if cfg.fusion.meta_model_path else None)
    outputs = []
    started_all = time.perf_counter()
    cpu_started_all = time.process_time()
    rss_peak = peak_rss_bytes()
    for item in items:
        path = Path(item["path"])
        if not path.is_file():
            outputs.append({"video_id": item["video_id"], "ground_truth": item["label"], "error": f"Missing video: {path}"})
            continue
        meta = probe_video(path)
        if adapter:
            adapter.reset()
        scorer = SequencePoseScorer(seq_model) if seq_model else None
        if video_clf:
            video_clf.reset()
        pose_window = PoseWindow(cfg.pose.window_seconds) if scorer else None
        repetition = RepetitionDetector(cfg.repetition)
        engine = TemporalEventEngine(cfg.events)
        sampled = person = valid_pose = pose_windows = video_windows = 0
        scores: list[dict] = []
        transitions: list[dict] = []
        candidate_seen = False
        confirmed = False
        last_state = EventState.IDLE
        max_gap = 0.0
        last_ts = None
        processing_start = time.perf_counter()
        cpu_start = time.process_time()
        for frame in iter_sampled_frames(path, target_fps):
            sampled += 1
            if last_ts is not None:
                max_gap = max(max_gap, frame.media_timestamp - last_ts)
            last_ts = frame.media_timestamp
            pose = adapter.infer(frame.image, frame.media_timestamp) if adapter else None
            bbox = pose.person.bbox if pose and pose.person else None
            vscore_obj = video_clf.push(frame.image, frame.media_timestamp, bbox) if video_clf else None
            vscore = vscore_obj.score if vscore_obj else None
            if vscore_obj is not None and (not scores or scores[-1].get("video_window") != [vscore_obj.window_start, vscore_obj.window_end]):
                video_windows += 1
            # Pose coverage is an input-quality diagnostic for every branch,
            # including CNN-only (person crops come from this same YOLO pass).
            if pose is not None and pose.person is not None:
                person += 1
                if int(np.isfinite(pose.person.keypoints).all(axis=1).sum()) > 0:
                    valid_pose += 1
            pscore_obj = None
            if scorer and pose is not None:
                pose_window.push(frame_features(pose))
                pscore_obj = scorer.update(pose, pose_window.features())
                if pscore_obj is not None:
                    pose_windows += 1
            pscore = pscore_obj.score if pscore_obj else None
            result = fusion.fuse(pscore, vscore)
            if pose is not None:
                repetition.update(pose)
            decision = engine.update(result.hybrid_score, frame.media_timestamp,
                                     hold=repetition.repetitive)
            last_state = decision.state
            confirmed = confirmed or decision.alert
            for tr in decision.transitions:
                if tr.to_state == EventState.FALL_CANDIDATE:
                    candidate_seen = True
                transitions.append({"timestamp_seconds": round(tr.media_timestamp, 4),
                                    "from": tr.from_state.value, "to": tr.to_state.value,
                                    "score": round(float(tr.score), 6) if tr.score is not None else None})
            scores.append({"timestamp_seconds": round(frame.media_timestamp, 4),
                           "pose_score": round(float(pscore), 6) if pscore is not None else None,
                           "cnn_lstm_score": round(float(vscore), 6) if vscore is not None else None,
                           "fused_score": round(float(result.hybrid_score), 6) if result.hybrid_score is not None else None,
                           "video_window": [round(vscore_obj.window_start, 4), round(vscore_obj.window_end, 4)] if vscore_obj else None})
            rss_peak = max(rss_peak, peak_rss_bytes())
        processing_seconds = time.perf_counter() - processing_start
        cpu_seconds = time.process_time() - cpu_start
        pose_coverage = valid_pose / sampled if sampled else 0.0
        scoring_count = pose_windows if mode == "guardian_pose" else video_windows if mode == "guardian_cnn" else sum(x["fused_score"] is not None for x in scores)
        sufficient = sampled > 0 and scoring_count > 0 and pose_coverage >= 0.75
        label = "Uncertain" if not sufficient else "Fall" if confirmed else "Uncertain" if candidate_seen or last_state in (EventState.POSSIBLE_EVENT, EventState.FALL_CANDIDATE) else "Normal"
        outputs.append({
            "video_id": item["video_id"], "ground_truth": item["label"], "mode": mode,
            "final_classification": label, "duration_seconds": meta.duration_seconds,
            "source_fps": meta.fps, "source_frames": meta.frame_count, "sampled_frames": sampled,
            "person_detections": person, "valid_pose_frames": valid_pose,
            "valid_pose_coverage": round(pose_coverage, 4), "pose_scored_windows": pose_windows,
            "cnn_lstm_scored_windows": video_windows,
            "peak_pose_score": max((s["pose_score"] for s in scores if s["pose_score"] is not None), default=None),
            "peak_cnn_lstm_score": max((s["cnn_lstm_score"] for s in scores if s["cnn_lstm_score"] is not None), default=None),
            "peak_fused_score": max((s["fused_score"] for s in scores if s["fused_score"] is not None), default=None),
            "final_event_state": last_state.value, "confirmed": confirmed, "transitions": transitions,
            "score_timeline": scores, "max_timestamp_gap_seconds": round(max_gap, 6),
            "processing_seconds": round(processing_seconds, 3),
            "sampled_fps": round(sampled / meta.duration_seconds, 3) if meta.duration_seconds else None,
            "processing_fps": round(sampled / processing_seconds, 3) if processing_seconds else None,
            "cpu_seconds": round(cpu_seconds, 3), "peak_rss_bytes": rss_peak,
            "error": None,
        })
    return {"mode": mode, "threshold": COMMON_THRESHOLD, "persistence_seconds": COMMON_PERSISTENCE_SECONDS,
            "target_sampling_fps": target_fps, "runtime_seconds": round(time.perf_counter()-started_all, 3),
            "cpu_seconds": round(time.process_time()-cpu_started_all, 3), "peak_rss_bytes": rss_peak, "videos": outputs}


def sookshma_mode(items: list[dict]) -> dict:
    sys.path.insert(0, str(PROJECT / "ai_runtime"))
    sys.path.insert(0, str(GUARDIAN))
    from worker import InferenceRuntime
    from services.inference.config import load_config
    cfg = load_config(PROJECT / "ai_runtime" / "guardianeye.local.yaml")
    runtime = InferenceRuntime(cfg)
    outputs = []
    all_start = time.perf_counter()
    cpu_all = time.process_time()
    rss_peak = peak_rss_bytes()
    for item in items:
        path = Path(item["path"])
        if not path.is_file():
            outputs.append({"video_id": item["video_id"], "ground_truth": item["label"], "error": f"Missing video: {path}"})
            continue
        start = time.perf_counter(); cpu = time.process_time()
        result = runtime.analyze_video(str(path), "phase57-" + item["video_id"], COMMON_THRESHOLD, COMMON_PERSISTENCE_SECONDS)
        elapsed = time.perf_counter()-start; cpu_elapsed=time.process_time()-cpu
        rss_peak=max(rss_peak,peak_rss_bytes())
        outputs.append({"video_id":item["video_id"],"ground_truth":item["label"],"mode":"sookshma_pose",
          "final_classification":result["label"],"duration_seconds":result["duration_seconds"],
          "source_fps":result["source_fps"],"sampled_frames":result["processed_frames"],
          "person_detections":result["person_frames"],"valid_pose_frames":result["valid_pose_frames"],
          "valid_pose_coverage":result["current_segment_valid_pose_coverage"],
          "pose_scored_windows":result["scored_frames"],"cnn_lstm_scored_windows":0,
          "peak_pose_score":result["score"],"peak_cnn_lstm_score":None,"peak_fused_score":result["score"],
          "final_event_state":result["last_event_state"],"confirmed":result["label"]=="Fall",
          "transitions":result["temporal_transitions"],"score_timeline":result["gru_score_sequence"],
          "max_timestamp_gap_seconds":result["maximum_timestamp_gap_seconds"],
          "processing_seconds":round(elapsed,3),"sampled_fps":result["observed_fps"],
          "processing_fps":round(result["processed_frames"]/elapsed,3) if elapsed else None,
          "cpu_seconds":round(cpu_elapsed,3),"peak_rss_bytes":rss_peak,"error":result.get("error")})
    runtime.models.pose_adapter.reset()
    return {"mode":"sookshma_pose","threshold":COMMON_THRESHOLD,"persistence_seconds":COMMON_PERSISTENCE_SECONDS,
      "target_sampling_fps":float(runtime.models.sequence_model.sample_fps or cfg.sampling.target_fps),
      "runtime_seconds":round(time.perf_counter()-all_start,3),"cpu_seconds":round(time.process_time()-cpu_all,3),
      "peak_rss_bytes":rss_peak,"videos":outputs}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    items=video_manifest()
    missing=[x for x in items if not Path(x["path"]).is_file()]
    if missing:
        raise SystemExit("Missing showcase video(s): " + ", ".join(x["video_id"] for x in missing))
    if "--mode" in sys.argv:
        mode=sys.argv[sys.argv.index("--mode")+1]
        result=sookshma_mode(items) if mode=="sookshma_pose" else guardian_mode(mode,items)
        out_path=OUT/f"{mode}.json"
        out_path.write_text(json.dumps(result,indent=2),encoding="utf-8")
        print(f"{mode}: wrote {out_path}")
        return
    summaries=[]
    for mode in MODES:
        proc=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--mode",mode],capture_output=True,text=True)
        if proc.returncode:
            raise RuntimeError(f"{mode} failed (exit {proc.returncode}):\n{proc.stderr[-6000:]}")
        result=json.loads((OUT/f"{mode}.json").read_text(encoding="utf-8"))
        out_path=OUT/f"{mode}.json"
        out_path.write_text(json.dumps(result,indent=2),encoding="utf-8")
        summaries.append(result)
        print(f"{mode}: wrote {out_path}")
    (OUT/"results.json").write_text(json.dumps(summaries,indent=2),encoding="utf-8")


if __name__ == "__main__":
    main()
