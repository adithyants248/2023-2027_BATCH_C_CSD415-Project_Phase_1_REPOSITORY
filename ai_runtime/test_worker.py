"""CPU integration smoke tests using GuardianEye's local test video and weights."""

from __future__ import annotations

import math
import os
import unittest
from unittest.mock import patch
from itertools import islice
from pathlib import Path

import numpy as np

from ai_runtime.worker import InferenceRuntime, RuntimeErrorResponse
from services.inference.config import load_config, resolve_path
from services.inference.pose import PoseFrame
from services.inference.pose_branch import SequencePoseScorer
from services.inference.skeleton import FRAME_FEATURES, SkeletonWindow
from services.inference.video_io import iter_sampled_frames


PROJECT = Path(__file__).resolve().parents[1]
GUARDIAN_ROOT = Path(os.environ.get("SDAI_GUARDIANEYE_ROOT", "")).expanduser()
SAMPLE_VIDEO = GUARDIAN_ROOT / "data" / "processed" / "mp4" / "caucafall-s01-fall-backwards.mp4"


class GuardianRuntimeSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SAMPLE_VIDEO.is_file():
            raise unittest.SkipTest(f"GuardianEye sample video is unavailable: {SAMPLE_VIDEO}")
        cls.config = load_config(PROJECT / "ai_runtime" / "guardianeye.local.yaml")
        cls.runtime = InferenceRuntime(cls.config)
        cls.video = list(iter_sampled_frames(SAMPLE_VIDEO, 16.0))

    def tearDown(self):
        with self.runtime.sessions_lock:
            session_ids = list(self.runtime.sessions)
        for session_id in session_ids:
            self.runtime.stop_session(session_id)

    def setUp(self):
        with self.runtime.models.inference_lock:
            self.runtime.models.pose_adapter.reset()

    def test_models_load_locally_and_on_cpu(self):
        self.assertIsNone(self.config.pose.fallback_model_name)
        self.assertEqual(self.runtime.models.pose_adapter.device, "cpu")
        self.assertEqual(self.runtime.models.sequence_model.device, "cpu")
        self.assertTrue(resolve_path(self.config.pose.checkpoint).is_file())
        self.assertTrue(resolve_path(self.config.pose.sequence_model_path).is_file())
        self.assertIsNotNone(self.runtime.models.video_classifier)
        self.assertEqual(self.runtime.models.video_classifier.device, "cpu")
        self.assertEqual(self.runtime.models.video_classifier.clip_length, 16)
        self.assertEqual(self.runtime.models.video_classifier.sample_fps, 8.0)

    def test_actual_yolo_pose_and_gru_sequence(self):
        self.assertGreaterEqual(len(self.video), 48)
        self.runtime.start_session("real-sequence", 0.7, 2.5)
        results = [
            self.runtime.process("real-sequence", frame.image, frame.media_timestamp)
            for frame in self.video[:48]
        ]
        scored = [result["fall_score"] for result in results if result["fall_score"] is not None]
        self.assertEqual(results[-1]["sequence_length"], 48)
        self.assertTrue(all(result["pose"]["person_detected"] for result in results))
        self.assertGreaterEqual(results[-1]["pose"]["person_count"], 1)
        self.assertGreater(len(scored), 0)
        self.assertTrue(all(math.isfinite(score) and 0 <= score <= 1 for score in scored))
        self.assertTrue(all(result["score_kind"] == "sequence" for result in results if result["fall_score"] is not None))

    def test_actual_uploaded_fall_sample_uses_timestamped_video_sampler(self):
        result = self.runtime.analyze_video(str(SAMPLE_VIDEO), "actual-upload", 0.7, 2.5)
        self.assertIn(result["label"], {"Fall", "Normal", "Uncertain"})
        self.assertGreaterEqual(result["processed_frames"], 48)
        self.assertTrue(result["cadence_supported"])
        self.assertIn(result["state"], {"fall_confirmed", "normal_activity", "insufficient_valid_temporal_data", "unresolved_temporal_candidate"})
        self.assertGreater(result["branch_latency_ms"]["video_mean"], 0)
        self.assertGreater(result["model_branches"]["cnn_lstm"]["scored_frames"], 0)
        self.assertIn("video", result["contributing_branches"])

    def test_original_keypoint_confidence_mask_is_preserved(self):
        frame = self.video[0]
        pose = self.runtime.models.pose_adapter.infer(frame.image, frame.media_timestamp)
        self.assertIsNotNone(pose.person)
        low = pose.person.keypoint_confidence < self.config.pose.keypoint_confidence_threshold
        self.assertTrue(low.any())
        self.assertTrue(all(math.isnan(float(value)) for value in pose.person.keypoints[low].ravel()))
        self.assertEqual(pose.person.keypoints.shape, (17, 2))

    def test_missing_pose_never_produces_a_gru_score(self):
        scorer = SequencePoseScorer(self.runtime.models.sequence_model)
        for index in range(20):
            missing = PoseFrame(float(index) / 16, 640, 480, None, 0)
            self.assertIsNone(scorer.update(missing, None))

    def test_original_skeleton_window_shape_values_and_left_padding(self):
        window = SkeletonWindow(48, min_frames=16)
        encoded = None
        for frame in self.video[:16]:
            pose = self.runtime.models.pose_adapter.infer(frame.image, frame.media_timestamp)
            encoded = window.push(pose)
        self.assertIsNotNone(encoded)
        self.assertEqual(encoded.shape, (48, FRAME_FEATURES))
        self.assertEqual(FRAME_FEATURES, 57)
        self.assertEqual(encoded.dtype.name, "float32")
        self.assertTrue(np.isfinite(encoded).all())
        self.assertTrue(np.all(encoded[:32] == 0))
        self.assertTrue(np.all(encoded[32:, 51] == 1))

    def test_two_fps_cadence_resets_instead_of_fabricating_a_sequence(self):
        self.runtime.start_session("slow-cadence", 0.7, 2.5)
        frame = self.video[0]
        first = self.runtime.process("slow-cadence", frame.image, 0.0)
        second = self.runtime.process("slow-cadence", frame.image, 0.5)
        self.assertIsNone(first["fall_score"])
        self.assertIsNone(second["fall_score"])
        self.assertFalse(second["cadence_valid"])
        self.assertEqual(second["sequence_frames"], 1)
        self.assertEqual(second["activity_status"], "insufficient_temporal_data")

    def test_shared_tracker_rejects_concurrent_sessions_and_resets_on_restart(self):
        self.runtime.start_session("session-a", 0.7, 2.5)
        with self.assertRaises(RuntimeErrorResponse) as error:
            self.runtime.start_session("session-b", 0.7, 2.5)
        self.assertEqual(error.exception.status, 409)
        self.runtime.stop_session("session-a")
        self.runtime.start_session("session-b", 0.7, 2.5)
        fresh = self.runtime.process("session-b", self.video[0].image, 0.0)
        self.assertEqual(fresh["sequence_frames"], 1)
        self.assertIsNone(fresh["fall_score"])

    def _analyze_mocked_video(
        self, label, frame_count=48, person=True, event_state="IDLE", miss_indices=(), gap_after=None, peak=True,
        threshold=0.7, persistence=2.5,
    ):
        from types import SimpleNamespace

        frames = []
        for i in range(frame_count):
            timestamp = i / 16
            if gap_after is not None and i > gap_after:
                timestamp += 0.5
            image = np.zeros((8, 8, 3), dtype=np.uint8)
            image[0, 0, 0] = i
            frames.append(SimpleNamespace(image=image, media_timestamp=timestamp))
        previous = [None]

        def mock_process(_session, image, timestamp, **kwargs):
            index = int(image[0, 0, 0])
            has_person = person and index not in miss_indices
            gap = kwargs.get("max_timestamp_gap") is not None and previous[0] is not None and timestamp - previous[0] > kwargs["max_timestamp_gap"]
            previous[0] = timestamp
            transitions = ([{"to": "RESET_GAP"}] if gap else [])
            if event_state == "FALL_CANDIDATE" and index == 15:
                transitions.append({"to": "FALL_CANDIDATE"})
            score = (0.91 if peak else 0.1) if has_person and index >= 15 else None
            return {
                "pose_status": "person_detected" if has_person else "no_person_detected",
                "valid_pose": has_person,
                "fall_score": score,
                "confirmed_event": label == "Fall" and not gap,
                "event_state": "ALERTED" if label == "Fall" else event_state,
                "timestamp_seconds": timestamp,
                "processing_ms": 1.0,
                "event_transitions": transitions,
            }
        with patch("ai_runtime.worker.probe_video", return_value=SimpleNamespace(fps=20.0, duration_seconds=3.0)), \
             patch("ai_runtime.worker.iter_sampled_frames", return_value=iter(frames)), \
             patch.object(self.runtime, "start_session"), \
             patch.object(self.runtime, "stop_session"), \
             patch.object(self.runtime, "process", side_effect=mock_process):
            return self.runtime.analyze_video("unused", "test-upload", threshold, persistence)

    def test_uploaded_fall_and_normal_labels_require_temporal_sequence(self):
        self.assertEqual(self._analyze_mocked_video("Fall")["label"], "Fall")
        self.assertEqual(self._analyze_mocked_video("Normal")["label"], "Normal")

    def test_uploaded_analysis_records_actual_runtime_configuration(self):
        result = self._analyze_mocked_video("Normal", threshold=0.73, persistence=3.1)
        config = result["inference_config"]
        self.assertEqual(config["gru_score_threshold"], 0.73)
        self.assertEqual(config["temporal_persistence_seconds"], 3.1)
        self.assertEqual(config["minimum_valid_pose_coverage"], result["minimum_valid_pose_coverage"])
        self.assertEqual(config["target_sampling_fps"], result["target_fps"])
        self.assertEqual(config["model_config_version"]["gru_model"], self.runtime.models.sequence_model.version)
        self.assertTrue(config["model_config_version"]["guardian_config_sha256"])

    def test_uploaded_video_with_insufficient_frames_is_uncertain(self):
        result = self._analyze_mocked_video("Normal", frame_count=10)
        self.assertEqual(result["label"], "Uncertain")
        self.assertEqual(result["state"], "insufficient_valid_temporal_data")

    def test_uploaded_video_without_person_is_uncertain(self):
        result = self._analyze_mocked_video("Normal", person=False)
        self.assertEqual(result["label"], "Uncertain")

    def test_occasional_missed_detections_are_allowed(self):
        result = self._analyze_mocked_video("Normal", miss_indices={4, 19, 37})
        self.assertEqual(result["label"], "Normal")
        self.assertEqual(result["valid_pose_frames"], 45)
        self.assertGreaterEqual(result["current_segment_valid_pose_coverage"], 0.75)

    def test_frequent_missed_detections_are_uncertain(self):
        result = self._analyze_mocked_video("Normal", miss_indices=set(range(0, 48, 2)))
        self.assertEqual(result["label"], "Uncertain")

    def test_long_person_gap_resets_segment_and_does_not_bridge_evidence(self):
        result = self._analyze_mocked_video("Normal", frame_count=80, gap_after=30)
        self.assertGreaterEqual(result["temporal_segment_resets"], 1)
        self.assertEqual(result["current_segment_frames"], 49)
        self.assertGreater(result["maximum_timestamp_gap_seconds"], result["allowed_timestamp_gap_seconds"])

    def test_high_peak_without_sustained_event_is_uncertain(self):
        result = self._analyze_mocked_video("Normal", event_state="FALL_CANDIDATE", peak=True)
        self.assertEqual(result["score"], 0.91)
        self.assertEqual(result["label"], "Uncertain")

    def test_unresolved_temporal_candidate_is_uncertain(self):
        result = self._analyze_mocked_video("Normal", event_state="FALL_CANDIDATE")
        self.assertEqual(result["label"], "Uncertain")


if __name__ == "__main__":
    unittest.main()
