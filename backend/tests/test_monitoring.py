import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
from fastapi import HTTPException
from fastapi.dependencies.utils import get_dependant
from starlette.requests import Request

from app.models import User
from app.routers.auth import current_user
from app.routers.monitoring import receive_camera_frame, start_monitoring
from app.services.ai_worker_client import AIWorkerError


def jpeg_frame() -> bytes:
    ok, encoded = cv2.imencode(".jpg", np.full((48, 64, 3), 120, dtype=np.uint8))
    if not ok:
        raise RuntimeError("OpenCV JPEG encoder is unavailable")
    return encoded.tobytes()


def frame_request(body: bytes, content_type: str = "image/jpeg") -> Request:
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return Request({
        "type": "http",
        "method": "POST",
        "path": "/api/monitoring/frame",
        "headers": [(b"content-type", content_type.encode("ascii"))],
    }, receive)


def frame_result() -> dict:
    return {
        "status": "ok",
        "timestamp_seconds": 0.0,
        "activity_status": "collecting_pose_sequence",
        "event_state": "IDLE",
        "fall_score": None,
        "score_kind": None,
        "score_interpretation": None,
        "confirmed_event": False,
        "incident_event_id": None,
        "incident_score": None,
        "incident_raised_now": False,
        "pose_status": "person_detected",
        "pose": {
            "frame_width": 64,
            "frame_height": 48,
            "person_detected": True,
            "person_count": 1,
            "bbox": [0.1, 0.1, 0.9, 0.9],
            "keypoints": [[0.5, 0.5]] * 17,
            "keypoint_confidence": [0.9] * 17,
            "track_id": 1,
            "keypoint_names": [str(i) for i in range(17)],
            "skeleton_edges": [],
        },
        "sequence_frames": 1,
        "minimum_frames": 16,
        "sequence_length": 48,
        "sequence_duration_seconds": 0.0,
        "target_fps": 16.0,
        "observed_fps": None,
        "cadence_valid": True,
        "last_gap_seconds": None,
        "repetition_count": 0,
        "repetitive_motion": False,
        "processing_ms": 50.0,
    }


class MonitoringFrameTests(unittest.TestCase):
    def setUp(self):
        self.user = SimpleNamespace(id=7, hospital_id=None)
        self.db = SimpleNamespace()

    def call_frame(self, payload: bytes, content_type: str = "image/jpeg"):
        return asyncio.run(receive_camera_frame(
            frame_request(payload, content_type),
            "test-session",
            0.0,
            self.user,
            self.db,
        ))

    def test_frame_endpoint_requires_existing_jwt_dependency(self):
        dependency_tree = get_dependant(path="/api/monitoring/frame", call=receive_camera_frame)
        self.assertTrue(any(dependency.call is current_user for dependency in dependency_tree.dependencies))

    def test_valid_jpeg_is_forwarded_and_returns_real_inference_contract(self):
        payload = jpeg_frame()
        expected = frame_result()
        with (
            patch("app.routers.monitoring.ensure_user_settings", return_value=[]),
            patch("app.routers.monitoring.flatten_settings", return_value={"save_history": True}),
            patch("app.routers.monitoring.live_monitoring_service.process_frame", return_value=expected) as process,
        ):
            result = self.call_frame(payload)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["sequence_frames"], 1)
        process.assert_called_once_with(self.user, "test-session", payload, 0.0, self.db)

    def test_empty_and_malformed_frames_are_rejected_before_inference(self):
        for payload in (b"", b"not a jpeg", b"\xff\xd8broken\xff\xd9"):
            with self.subTest(payload_length=len(payload)):
                with self.assertRaises(HTTPException) as error:
                    self.call_frame(payload)
                self.assertEqual(error.exception.status_code, 422)

    def test_oversized_frame_is_rejected_before_decode(self):
        with patch("app.routers.monitoring.MAX_CAMERA_FRAME_BYTES", 32):
            with self.assertRaises(HTTPException) as error:
                self.call_frame(b"x" * 33)
        self.assertEqual(error.exception.status_code, 413)

    def test_non_jpeg_content_type_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            self.call_frame(jpeg_frame(), "application/octet-stream")
        self.assertEqual(error.exception.status_code, 415)

    def test_worker_failure_is_reported_as_service_unavailable(self):
        with (
            patch("app.routers.monitoring.ensure_user_settings", return_value=[]),
            patch("app.routers.monitoring.flatten_settings", return_value={"save_history": True}),
            patch("app.routers.monitoring.live_monitoring_service.process_frame", side_effect=AIWorkerError(503, "worker offline")),
        ):
            with self.assertRaises(HTTPException) as error:
                self.call_frame(jpeg_frame())
        self.assertEqual(error.exception.status_code, 503)
        self.assertIn("worker offline", error.exception.detail)

    def test_session_start_keeps_authentication_and_surfaces_ai_unavailable(self):
        dependency_tree = get_dependant(path="/api/monitoring/sessions", call=start_monitoring)
        self.assertTrue(any(dependency.call is current_user for dependency in dependency_tree.dependencies))
        with (
            patch("app.routers.monitoring.ensure_user_settings", return_value=[]),
            patch("app.routers.monitoring.flatten_settings", return_value={}),
            patch("app.routers.monitoring.live_monitoring_service.start_session", side_effect=AIWorkerError(503, "loading")),
        ):
            with self.assertRaises(HTTPException) as error:
                start_monitoring(self.user, self.db)
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
