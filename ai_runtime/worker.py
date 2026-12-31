"""Local, persistent GuardianEye pose-GRU worker for Sookshma.

The service binds only to loopback. The FastAPI backend starts it as a child
process and authenticates every non-health request with an ephemeral token.
Model weights are loaded once per process; temporal state is per session.
"""

from __future__ import annotations

import json
import hashlib
import logging
import math
import os
import sys
import threading
import tempfile
import time
import uuid
from collections import deque
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import cv2
import numpy as np

GUARDIAN_ROOT = Path(os.environ.get("SDAI_GUARDIANEYE_ROOT", "")).expanduser()
if not os.environ.get("SDAI_GUARDIANEYE_ROOT", "").strip():
    raise RuntimeError("SDAI_GUARDIANEYE_ROOT must point to the local GuardianEye checkout")
if str(GUARDIAN_ROOT) not in sys.path:
    sys.path.insert(0, str(GUARDIAN_ROOT))

from services.inference.config import EventConfig, GuardianEyeConfig, load_config, resolve_device, resolve_path  # noqa: E402
from services.inference.events import EventState, TemporalEventEngine  # noqa: E402
from services.inference.features import PoseWindow, frame_features  # noqa: E402
from services.inference.fusion import ScoreFusion  # noqa: E402
from services.inference.pose import COCO_SKELETON, PoseFrame, YoloPoseAdapter  # noqa: E402
from services.inference.pose_branch import SequenceModel, SequencePoseScorer  # noqa: E402
from services.inference.repetition import RepetitionDetector  # noqa: E402
from services.inference.video_io import iter_sampled_frames, probe_video  # noqa: E402
from services.inference.video_branch import TemporalVideoClassifier  # noqa: E402

log = logging.getLogger("sookshma.ai_runtime")
EXPECTED_TOKEN = os.environ.get("SDAI_AI_WORKER_TOKEN", "")
FRAME_MAX_BYTES = 2 * 1024 * 1024
CADENCE_TOLERANCE = 0.75  # allows source-frame timestamp quantization around 16 FPS
WINDOW_DURATION_TOLERANCE_SECONDS = 0.15
# Upload sufficiency: GuardianEye's own min_frames must be valid in one
# continuous segment, one GRU window must score, and >=75% of that segment
# must contain a selected person with at least one confidence-valid COCO joint.
# A gap above 1.75 target intervals resets the whole temporal segment; this
# reuses the live cadence tolerance and prevents evidence bridging.
MIN_VALID_POSE_COVERAGE = 0.75


class RuntimeErrorResponse(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _pose_payload(pose: PoseFrame) -> dict:
    person = pose.person
    if person is None:
        return {
            "frame_width": pose.frame_width,
            "frame_height": pose.frame_height,
            "person_detected": False,
            "person_count": pose.num_people,
            "bbox": None,
            "keypoints": None,
            "keypoint_confidence": None,
            "track_id": None,
            "keypoint_names": list(pose.keypoint_names),
            "skeleton_edges": [],
        }
    keypoints = [
        None if not np.isfinite(point).all() else [round(float(point[0]), 5), round(float(point[1]), 5)]
        for point in person.keypoints
    ]
    return {
        "frame_width": pose.frame_width,
        "frame_height": pose.frame_height,
        "person_detected": True,
        "person_count": pose.num_people,
        "bbox": [round(float(value), 5) for value in person.bbox],
        "keypoints": keypoints,
        "keypoint_confidence": [round(float(value), 5) for value in person.keypoint_confidence],
        "track_id": person.track_id,
        "keypoint_names": list(pose.keypoint_names),
        "skeleton_edges": [
            [pose.keypoint_names.index(first), pose.keypoint_names.index(second)]
            for first, second in COCO_SKELETON
            if first in pose.keypoint_names and second in pose.keypoint_names
        ],
    }


class HybridSession:
    """Shared model bundle with session-scoped temporal buffers and events."""

    def __init__(self, models: "RuntimeModels", session_id: str, events: EventConfig):
        self.models = models
        self.session_id = session_id
        self.window = PoseWindow(models.config.pose.window_seconds)
        self.pose_scorer = SequencePoseScorer(models.sequence_model)
        self.repetition = RepetitionDetector(models.config.repetition)
        self.engine = TemporalEventEngine(events)
        self.video_classifier = models.video_classifier
        if self.video_classifier is not None:
            self.video_classifier.reset()
        self.fusion = ScoreFusion(
            models.config.fusion.pose_weight,
            models.config.fusion.video_weight,
            resolve_path(models.config.fusion.meta_model_path) if models.config.fusion.meta_model_path else None,
        )
        self.sequence_length = models.sequence_model.length
        self.min_frames = models.sequence_model.min_frames
        self.sample_fps = float(models.sequence_model.sample_fps or models.config.sampling.target_fps)
        self.last_timestamp: float | None = None
        self.timestamps: deque[float] = deque(maxlen=self.sequence_length)
        self.frames_since_reset = 0
        self.last_gap_seconds: float | None = None
        self.incident_event_id: str | None = None
        self.incident_score: float | None = None
        self.lock = threading.Lock()

    def reset_temporal(self) -> None:
        self.window.reset()
        self.pose_scorer.reset()
        self.repetition.reset()
        self.engine.reset()
        self.timestamps.clear()
        self.frames_since_reset = 0
        self.incident_event_id = None
        self.incident_score = None
        if self.video_classifier is not None:
            self.video_classifier.reset()

    def process(
        self,
        image: np.ndarray,
        timestamp: float,
        enforce_cadence: bool = True,
        max_timestamp_gap: float | None = None,
    ) -> dict:
        if not math.isfinite(timestamp) or timestamp < 0:
            raise RuntimeErrorResponse(422, "Frame timestamp must be a finite non-negative number")
        with self.lock:
            if self.last_timestamp is not None and timestamp <= self.last_timestamp:
                raise RuntimeErrorResponse(409, "Frame timestamps must increase within a monitoring session")
            gap = timestamp - self.last_timestamp if self.last_timestamp is not None else None
            nominal = 1.0 / self.sample_fps
            cadence_ok = (not enforce_cadence) or gap is None or abs(gap - nominal) <= nominal * CADENCE_TOLERANCE
            gap_reset = max_timestamp_gap is not None and gap is not None and gap > max_timestamp_gap
            prior_state = self.engine.state.value
            if gap_reset:
                self.reset_temporal()
                cadence_ok = False
            if not cadence_ok:
                if not gap_reset:
                    self.reset_temporal()
                self.last_gap_seconds = gap
            self.last_timestamp = timestamp

            candidate_times = [*self.timestamps, timestamp][-self.sequence_length:]
            expected_duration = max(0, len(candidate_times) - 1) / self.sample_fps
            actual_duration = candidate_times[-1] - candidate_times[0] if len(candidate_times) > 1 else 0.0
            if len(candidate_times) >= self.min_frames and abs(actual_duration - expected_duration) > WINDOW_DURATION_TOLERANCE_SECONDS:
                self.reset_temporal()
                cadence_ok = False

            started = time.perf_counter()
            with self.models.inference_lock:
                pose = self.models.pose_adapter.infer(image, timestamp)
                self.window.push(frame_features(pose))
                features = self.window.features()
                pose_score = self.pose_scorer.update(pose, features) if cadence_ok else None
                pose_elapsed_ms = (time.perf_counter() - started) * 1000
                video_score = None
                video_elapsed_ms = 0.0
                if cadence_ok and self.video_classifier is not None:
                    video_started = time.perf_counter()
                    bbox = pose.person.bbox if pose.person is not None else None
                    video_score = self.video_classifier.push(image, timestamp, bbox)
                    video_elapsed_ms = (time.perf_counter() - video_started) * 1000
            self.frames_since_reset += 1
            self.timestamps.append(timestamp)

            score = pose_score.score if pose_score is not None else None
            valid_keypoints = int(np.isfinite(pose.person.keypoints).all(axis=1).sum()) if pose.person is not None else 0
            valid_pose = pose.person is not None and valid_keypoints > 0
            reversals = self.repetition.update(pose)
            video_value = video_score.score if video_score is not None else None
            fusion = self.fusion.fuse(score, video_value)
            decision = self.engine.update(
                fusion.hybrid_score,
                timestamp,
                hold=self.repetition.repetitive,
            )
            if decision.alert:
                self.incident_event_id = uuid.uuid4().hex
                self.incident_score = fusion.hybrid_score
            if self.engine.state == EventState.IDLE:
                self.incident_event_id = None
                self.incident_score = None

            if self.engine.state in (EventState.ALERTED, EventState.COOLDOWN) and self.incident_event_id:
                activity = "fall_confirmed"
            elif self.engine.state in (EventState.POSSIBLE_EVENT, EventState.FALL_CANDIDATE):
                activity = "potential_fall"
            elif not cadence_ok:
                activity = "insufficient_temporal_data"
            elif pose.person is None:
                activity = "insufficient_temporal_data"
            elif score is None:
                activity = "collecting_pose_sequence"
            else:
                activity = "normal_activity"

            input_fps = None
            if len(self.timestamps) >= 2:
                intervals = np.diff(np.asarray(self.timestamps, dtype=np.float64))
                positive = intervals[intervals > 0]
                if len(positive):
                    input_fps = round(float(1.0 / np.median(positive)), 2)

            duration = self.timestamps[-1] - self.timestamps[0] if len(self.timestamps) > 1 else 0.0
            total_processing_ms = (time.perf_counter() - started) * 1000
            return {
                "status": "ok",
                "timestamp_seconds": round(timestamp, 4),
                "activity_status": activity,
                "event_state": self.engine.state.value,
                "fall_score": round(float(score), 6) if score is not None else None,
                "video_score": round(float(video_value), 6) if video_value is not None else None,
                "fused_score": round(float(fusion.hybrid_score), 6) if fusion.hybrid_score is not None else None,
                "fusion_method": fusion.method,
                "contributing_branches": list(fusion.contributing),
                "video_branch_status": "scoring" if video_value is not None else (
                    "collecting_sequence" if self.video_classifier is not None else "unavailable"
                ),
                "video_window_start_seconds": round(video_score.window_start, 4) if video_score else None,
                "video_window_end_seconds": round(video_score.window_end, 4) if video_score else None,
                "score_kind": pose_score.kind if pose_score is not None else None,
                "score_interpretation": "Temperature-calibrated GuardianEye pose-GRU fall score in [0, 1]",
                "confirmed_event": bool(self.incident_event_id),
                "incident_event_id": self.incident_event_id,
                "incident_score": round(float(self.incident_score), 6) if self.incident_score is not None else None,
                "incident_raised_now": decision.alert,
                "pose_status": "person_detected" if pose.person is not None else "no_person_detected",
                "valid_pose": valid_pose,
                "valid_keypoint_count": valid_keypoints,
                "pose": _pose_payload(pose),
                "sequence_frames": min(self.frames_since_reset, self.sequence_length),
                "minimum_frames": self.min_frames,
                "sequence_length": self.sequence_length,
                "sequence_duration_seconds": round(duration, 4),
                "expected_sequence_duration_seconds": round(max(0, len(self.timestamps) - 1) / self.sample_fps, 4),
                "target_fps": self.sample_fps,
                "observed_fps": input_fps,
                "cadence_valid": cadence_ok,
                "last_gap_seconds": round(self.last_gap_seconds, 4) if self.last_gap_seconds is not None else None,
                "repetition_count": reversals,
                "repetitive_motion": self.repetition.repetitive,
                "pose_inference_ms": round(pose_elapsed_ms, 2),
                "video_inference_ms": round(video_elapsed_ms, 2),
                "fusion_decision_ms": round(max(0.0, (time.perf_counter() - started) * 1000 - pose_elapsed_ms - video_elapsed_ms), 2),
                "processing_ms": round(total_processing_ms, 2),
                "inference_fps": round(1000.0 / total_processing_ms, 2) if total_processing_ms > 0 else None,
                "event_transitions": ([{
                    "from": prior_state,
                    "to": "RESET_GAP",
                    "timestamp_seconds": round(timestamp, 4),
                    "gap_seconds": round(gap, 4) if gap is not None else None,
                }] if gap_reset else []) + [{
                    "from": transition.from_state.value,
                    "to": transition.to_state.value,
                    "timestamp_seconds": round(transition.media_timestamp, 4),
                    "score": round(float(transition.score), 6) if transition.score is not None else None,
                } for transition in decision.transitions],
            }


class RuntimeModels:
    def __init__(self, config: GuardianEyeConfig):
        self.config = config
        self.inference_lock = threading.Lock()
        self.pose_adapter = YoloPoseAdapter(config.pose)
        self.pose_adapter.load()
        checkpoint = resolve_path(config.pose.sequence_model_path) if config.pose.sequence_model_path else None
        if checkpoint is None or not checkpoint.is_file():
            raise FileNotFoundError(f"Skeleton GRU checkpoint is missing: {checkpoint}")
        self.sequence_model = SequenceModel(checkpoint, resolve_device(config.pose.device))
        self.video_classifier: TemporalVideoClassifier | None = None
        self.video_error: str | None = None
        video_checkpoint = resolve_path(config.video_classifier.checkpoint)
        try:
            self.video_classifier = TemporalVideoClassifier(
                video_checkpoint,
                resolve_device(config.video_classifier.device),
                config.video_classifier.stride_frames,
            )
            log.info(
                "CNN-LSTM loaded checkpoint=%s device=%s input=%s frames=%d sample_fps=%s",
                video_checkpoint,
                self.video_classifier.device,
                self.video_classifier.input_mode,
                self.video_classifier.clip_length,
                self.video_classifier.sample_fps,
            )
        except Exception as error:
            self.video_error = str(error)
            log.exception("CNN-LSTM unavailable; explicit pose-only fallback will be used")


class InferenceRuntime:
    def __init__(self, config: GuardianEyeConfig):
        self.config = config
        self.models = RuntimeModels(config)
        self.sessions: dict[str, HybridSession] = {}
        self.sessions_lock = threading.RLock()
        self.active_session_id: str | None = None

    def start_session(self, session_id: str, threshold: float, verification_seconds: float) -> dict:
        if not session_id or len(session_id) > 80:
            raise RuntimeErrorResponse(422, "Invalid monitoring session id")
        if not (0.4 <= threshold <= 0.95) or not (1.0 <= verification_seconds <= 5.0):
            raise RuntimeErrorResponse(422, "Detection settings are outside their supported range")
        with self.sessions_lock:
            if session_id in self.sessions:
                raise RuntimeErrorResponse(409, "Monitoring session already exists")
            if self.active_session_id is not None:
                raise RuntimeErrorResponse(409, "Another camera session is using the shared YOLO tracker")
            events = EventConfig(
                possible_threshold=threshold,
                candidate_threshold=threshold,
                persistence_seconds=verification_seconds,
                release_seconds=self.config.events.release_seconds,
                cooldown_seconds=self.config.events.cooldown_seconds,
            )
            with self.models.inference_lock:
                self.models.pose_adapter.reset()
                if self.models.video_classifier is not None:
                    self.models.video_classifier.reset()
            session = HybridSession(self.models, session_id, events)
            self.sessions[session_id] = session
            self.active_session_id = session_id
            return {"status": "monitoring", "session_id": session_id, "target_fps": session.sample_fps}

    def stop_session(self, session_id: str) -> dict:
        with self.sessions_lock:
            if session_id not in self.sessions:
                return {"status": "stopped", "session_id": session_id}
            del self.sessions[session_id]
            if self.active_session_id == session_id:
                self.active_session_id = None
                with self.models.inference_lock:
                    self.models.pose_adapter.reset()
                    if self.models.video_classifier is not None:
                        self.models.video_classifier.reset()
            return {"status": "stopped", "session_id": session_id}

    def process(
        self,
        session_id: str,
        image: np.ndarray,
        timestamp: float,
        enforce_cadence: bool = True,
        max_timestamp_gap: float | None = None,
    ) -> dict:
        with self.sessions_lock:
            session = self.sessions.get(session_id)
            if session is None:
                raise RuntimeErrorResponse(404, "Monitoring session is not active")
            # Stop waits for an in-flight analysis and cannot leave a frame
            # running after the session has been removed.
            return session.process(
                image, timestamp, enforce_cadence=enforce_cadence, max_timestamp_gap=max_timestamp_gap
            )

    def analyze_video(self, path: str, session_id: str, threshold: float, verification_seconds: float) -> dict:
        metadata = probe_video(path)
        target_fps = float(self.models.sequence_model.sample_fps or self.config.sampling.target_fps)
        self.start_session(session_id, threshold, verification_seconds)
        processed = 0
        detected = 0
        valid_poses = 0
        scored = 0
        confirmed = False
        candidate_observed = False
        peak_score = None
        peak_video_score = None
        peak_fused_score = None
        pose_scored = 0
        video_scored = 0
        fused_scored = 0
        pose_latency_ms = []
        video_latency_ms = []
        fusion_methods: set[str] = set()
        last = None
        first_timestamp = None
        current_segment_frames = 0
        current_segment_valid_poses = 0
        current_segment_scored = 0
        max_allowed_gap = (1.0 / target_fps) * (1.0 + CADENCE_TOLERANCE)
        max_observed_gap = 0.0
        previous_timestamp = None
        sampled_timestamps = []
        transitions = []
        score_sequence = []
        segment_reset_count = 0
        analysis_started = time.perf_counter()
        try:
            for sampled in iter_sampled_frames(path, target_fps):
                if first_timestamp is None:
                    first_timestamp = sampled.media_timestamp
                sampled_timestamps.append(sampled.media_timestamp)
                last = self.process(
                    session_id,
                    sampled.image,
                    sampled.media_timestamp,
                    enforce_cadence=False,
                    max_timestamp_gap=max_allowed_gap,
                )
                if last.get("event_transitions") and last["event_transitions"][0].get("to") == "RESET_GAP":
                    current_segment_frames = current_segment_valid_poses = current_segment_scored = 0
                    segment_reset_count += 1
                if previous_timestamp is not None:
                    max_observed_gap = max(max_observed_gap, sampled.media_timestamp - previous_timestamp)
                previous_timestamp = sampled.media_timestamp
                processed += 1
                if last["pose_status"] == "person_detected":
                    detected += 1
                current_segment_frames += 1
                if last["valid_pose"]:
                    valid_poses += 1
                    current_segment_valid_poses += 1
                if last["fall_score"] is not None:
                    scored += 1
                    current_segment_scored += 1
                    peak_score = max(peak_score or 0.0, last["fall_score"])
                    score_sequence.append({"timestamp_seconds": last["timestamp_seconds"], "score": last["fall_score"]})
                    pose_scored += 1
                if last.get("video_score") is not None:
                    video_scored += 1
                    peak_video_score = max(peak_video_score or 0.0, last["video_score"])
                if last.get("fused_score") is not None:
                    fused_scored += 1
                    peak_fused_score = max(peak_fused_score or 0.0, last["fused_score"])
                    fusion_methods.add(last.get("fusion_method", "none"))
                pose_latency_ms.append(last.get("pose_inference_ms", 0.0))
                video_latency_ms.append(last.get("video_inference_ms", 0.0))
                confirmed = confirmed or bool(last["confirmed_event"])
                frame_transitions = last.get("event_transitions", [])
                candidate_observed = candidate_observed or any(
                    transition.get("to") == EventState.FALL_CANDIDATE.value for transition in frame_transitions
                )
                transitions.extend(frame_transitions)
        finally:
            self.stop_session(session_id)
        minimum = self.models.sequence_model.min_frames
        cadence_supported = metadata.fps >= target_fps * 0.95
        required_window = self.models.sequence_model.length
        coverage = current_segment_valid_poses / current_segment_frames if current_segment_frames else 0.0
        sufficient = (
            current_segment_valid_poses >= minimum
            and current_segment_scored >= 1
            and coverage >= MIN_VALID_POSE_COVERAGE
            and cadence_supported
        )
        if not sufficient:
            label, state = "Uncertain", "insufficient_valid_temporal_data"
        elif confirmed:
            label, state = "Fall", "fall_confirmed"
        elif candidate_observed or (last and last["event_state"] not in (EventState.IDLE.value, EventState.COOLDOWN.value)):
            label, state = "Uncertain", "unresolved_temporal_candidate"
        else:
            label, state = "Normal", "normal_activity"
        intervals = np.diff(np.asarray(sampled_timestamps, dtype=np.float64))
        observed_fps = round(float(1.0 / np.median(intervals)), 2) if len(intervals) and np.all(intervals > 0) else None
        return {
            "label": label,
            "state": state,
            "score": peak_fused_score if peak_fused_score is not None else peak_score,
            "pose_score": peak_score,
            "video_score": peak_video_score,
            "fused_score": peak_fused_score,
            "fusion_method": "meta" if "meta" in fusion_methods else "pose_only_fallback",
            "contributing_branches": (["pose", "video"] if video_scored else (["pose"] if pose_scored else [])),
            "model_branches": {
                "yolo_pose": {"available": True, "checkpoint": str(resolve_path(self.config.pose.checkpoint))},
                "skeleton_gru": {"available": True, "checkpoint": str(resolve_path(self.config.pose.sequence_model_path))},
                "cnn_lstm": {
                    "available": self.models.video_classifier is not None,
                    "checkpoint": str(resolve_path(self.config.video_classifier.checkpoint)),
                    "detail": self.models.video_error,
                    "scored_frames": video_scored,
                },
                "fusion": {"method": "meta" if "meta" in fusion_methods else "pose_only_fallback", "observed_methods": sorted(fusion_methods), "scored_frames": fused_scored},
            },
            "branch_latency_ms": {
                "pose_mean": round(float(np.mean(pose_latency_ms)), 2) if pose_latency_ms else None,
                "video_mean": round(float(np.mean(video_latency_ms)), 2) if video_latency_ms else None,
            },
            "score_kind": "fused_meta" if fused_scored else ("sequence" if scored else None),
            "processed_frames": processed,
            "person_frames": detected,
            "valid_pose_frames": valid_poses,
            "scored_frames": scored,
            "minimum_frames": minimum,
            "required_window_frames": required_window,
            "current_segment_frames": current_segment_frames,
            "current_segment_valid_pose_frames": current_segment_valid_poses,
            "current_segment_scored_windows": current_segment_scored,
            "minimum_valid_pose_coverage": MIN_VALID_POSE_COVERAGE,
            "current_segment_valid_pose_coverage": round(coverage, 4),
            "sequence_length": self.models.sequence_model.length,
            "target_fps": target_fps,
            "source_fps": metadata.fps,
            "cadence_supported": cadence_supported,
            "observed_fps": observed_fps,
            "maximum_timestamp_gap_seconds": round(max_observed_gap, 4),
            "allowed_timestamp_gap_seconds": round(max_allowed_gap, 4),
            "temporal_segment_resets": segment_reset_count,
            "gru_score_sequence": score_sequence,
            "temporal_transitions": transitions,
            "candidate_observed": candidate_observed,
            "inference_config": {
                "gru_score_threshold": float(threshold),
                "temporal_persistence_seconds": float(verification_seconds),
                "minimum_valid_pose_coverage": MIN_VALID_POSE_COVERAGE,
                "target_sampling_fps": target_fps,
                "model_config_version": {
                    "yolo_model": self.models.pose_adapter.model_name,
                    "gru_model": self.models.sequence_model.version,
                    "guardian_config_sha256": hashlib.sha256(
                        json.dumps(self.config.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode("utf-8")
                    ).hexdigest(),
                },
            },
            "duration_seconds": metadata.duration_seconds,
            "last_event_state": last["event_state"] if last else EventState.IDLE.value,
            "processing_ms": round(float(sum(pose_latency_ms) + sum(video_latency_ms)), 2),
            "processing_fps": round(processed / max(0.001, (time.perf_counter() - analysis_started)), 2) if processed else 0.0,
        }

    def health(self) -> dict:
        return {
            "status": "ready",
            "pose_model": self.models.pose_adapter.model_name,
            "pose_device": self.models.pose_adapter.device,
            "pose_scorer": "sequence",
            "gru_model": self.models.sequence_model.version,
            "gru_device": self.models.sequence_model.device,
            "target_fps": self.models.sequence_model.sample_fps or self.config.sampling.target_fps,
            "sequence_length": self.models.sequence_model.length,
            "minimum_frames": self.models.sequence_model.min_frames,
            "video_classifier": "ready" if self.models.video_classifier is not None else "unavailable_pose_only_fallback",
            "video_detail": self.models.video_error,
            "fusion": "meta_when_both_scores_available; pose_only_during_warmup_or_fallback",
        }


class WorkerServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, runtime: InferenceRuntime):
        self.runtime = runtime
        super().__init__(address, handler)


class Handler(BaseHTTPRequestHandler):
    server: WorkerServer
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        log.info("worker_http " + fmt, *args)

    def _send(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self) -> bool:
        supplied = self.headers.get("X-Sookshma-Worker-Token", "")
        import hmac

        return bool(EXPECTED_TOKEN) and hmac.compare_digest(supplied, EXPECTED_TOKEN)

    def _json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise RuntimeErrorResponse(400, "Invalid Content-Length") from exc
        if length <= 0 or length > 8192:
            raise RuntimeErrorResponse(413, "Worker request body has invalid size")
        try:
            return json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise RuntimeErrorResponse(400, "Malformed JSON body") from exc

    def do_GET(self) -> None:
        if urlparse(self.path).path != "/health":
            self._send(404, {"detail": "Not found"})
            return
        self._send(200, self.server.runtime.health())

    def do_POST(self) -> None:
        if not self._authorized():
            self._send(401, {"detail": "Worker authentication failed"})
            return
        try:
            path = urlparse(self.path).path.rstrip("/")
            if path == "/sessions":
                body = self._json_body()
                if not isinstance(body, dict):
                    raise RuntimeErrorResponse(422, "Session request must be a JSON object")
                try:
                    threshold = float(body.get("threshold", 0.7))
                    verification_seconds = float(body.get("verification_seconds", 2.5))
                except (TypeError, ValueError) as exc:
                    raise RuntimeErrorResponse(422, "Detection settings must be numbers") from exc
                result = self.server.runtime.start_session(
                    str(body.get("session_id", "")),
                    threshold,
                    verification_seconds,
                )
                self._send(201, result)
                return
            if path == "/analyze-video":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError as exc:
                    raise RuntimeErrorResponse(400, "Invalid Content-Length") from exc
                if length <= 0 or length > 100 * 1024 * 1024:
                    raise RuntimeErrorResponse(413, "Video is empty or exceeds the 100 MiB limit")
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise RuntimeErrorResponse(422, "Video body ended before Content-Length")
                threshold = float(self.headers.get("X-Fall-Threshold", "0.7"))
                verification_seconds = float(self.headers.get("X-Verification-Seconds", "2.5"))
                with tempfile.NamedTemporaryFile(suffix=".video", delete=False) as temporary:
                    temporary.write(raw)
                    video_path = temporary.name
                try:
                    result = self.server.runtime.analyze_video(
                        video_path, uuid.uuid4().hex, threshold, verification_seconds
                    )
                finally:
                    Path(video_path).unlink(missing_ok=True)
                self._send(200, result)
                return
            parts = [unquote(part) for part in path.split("/") if part]
            if len(parts) != 3 or parts[0] != "sessions" or parts[2] != "frames":
                self._send(404, {"detail": "Not found"})
                return
            try:
                timestamp = float(self.headers.get("X-Frame-Timestamp", "nan"))
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise RuntimeErrorResponse(400, "Invalid frame timestamp or Content-Length") from exc
            if length <= 0 or length > FRAME_MAX_BYTES:
                raise RuntimeErrorResponse(413, "Frame is empty or exceeds the worker size limit")
            if self.headers.get_content_type() != "image/jpeg":
                raise RuntimeErrorResponse(415, "Frame must use image/jpeg")
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise RuntimeErrorResponse(422, "Frame body ended before Content-Length")
            encoded = np.frombuffer(raw, dtype=np.uint8)
            image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
            if image is None or image.size == 0:
                raise RuntimeErrorResponse(422, "Frame could not be decoded as JPEG")
            result = self.server.runtime.process(parts[1], image, timestamp)
            self._send(200, result)
        except RuntimeErrorResponse as exc:
            self._send(exc.status, {"detail": str(exc)})
        except Exception as exc:  # noqa: BLE001 - never expose stack traces over the local protocol
            log.exception("Worker request failed")
            self._send(500, {"detail": f"Inference worker failed: {type(exc).__name__}"})

    def do_DELETE(self) -> None:
        if not self._authorized():
            self._send(401, {"detail": "Worker authentication failed"})
            return
        parts = [unquote(part) for part in urlparse(self.path).path.split("/") if part]
        if len(parts) != 2 or parts[0] != "sessions":
            self._send(404, {"detail": "Not found"})
            return
        self._send(200, self.server.runtime.stop_session(parts[1]))


def main() -> None:
    logging.basicConfig(level=os.environ.get("SDAI_AI_LOG_LEVEL", "INFO"))
    if not EXPECTED_TOKEN:
        raise RuntimeError("SDAI_AI_WORKER_TOKEN is required")
    config_path = os.environ.get("GUARDIANEYE_CONFIG")
    if not config_path:
        raise RuntimeError("GUARDIANEYE_CONFIG must point to the local-only AI config")
    config = load_config(config_path)
    if config.pose.fallback_model_name is not None:
        raise RuntimeError("Automatic pose-model downloads are disabled; fallback_model_name must be null")
    runtime = InferenceRuntime(config)
    host = os.environ.get("SDAI_AI_WORKER_HOST", "127.0.0.1")
    port = int(os.environ.get("SDAI_AI_WORKER_PORT", "8765"))
    server = WorkerServer((host, port), Handler, runtime)
    log.info("GuardianEye worker ready on %s:%s", host, port)
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
