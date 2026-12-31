from pathlib import Path
from unittest.mock import Mock

import pytest

from app.services.ai_worker_client import AIWorkerClient, AIWorkerError


def test_start_reports_missing_guardian_config():
    client = AIWorkerClient()
    client.python = Path(__file__).resolve()
    client.script = Path(__file__).resolve()
    client.guardian_root = Path(__file__).resolve().parent
    client.config = client.guardian_root / "missing-guardianeye.local.yaml"

    client.start()

    assert client.process is None
    assert "GuardianEye runtime config is missing" in client.last_error


def test_video_readiness_rejects_missing_cnn_branch():
    client = AIWorkerClient()
    client.start = Mock()
    client.status = Mock(return_value={
        "status": "ready",
        "video_classifier": "unavailable_pose_only_fallback",
        "video_detail": "checkpoint file not found",
    })

    with pytest.raises(AIWorkerError, match="CNN-LSTM is unavailable: checkpoint file not found"):
        client.ensure_ready(require_video=True)


def test_video_upload_waits_for_pose_gru_and_cnn_readiness():
    client = AIWorkerClient()
    readiness = Mock(return_value={"status": "ready", "video_classifier": "ready"})
    request = Mock(return_value={"label": "Normal", "pose_score": 0.2, "video_score": 0.3})
    client.ensure_ready = readiness
    client._request = request

    result = client.analyze_video(b"video", 0.7, 2.5)

    readiness.assert_called_once_with(timeout=120.0, require_video=True)
    assert request.call_args.args[:2] == ("POST", "/analyze-video")
    assert result["video_score"] == 0.3
