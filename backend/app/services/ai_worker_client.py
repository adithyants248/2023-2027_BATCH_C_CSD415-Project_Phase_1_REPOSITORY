"""Lifecycle and private HTTP client for the isolated GuardianEye process."""

from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
AI_ROOT = PROJECT_ROOT / "ai_runtime"


class AIWorkerError(RuntimeError):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


class AIWorkerClient:
    """Start one model process and send bounded local HTTP requests to it."""

    def __init__(self) -> None:
        windows_python = AI_ROOT / ".venv" / "Scripts" / "python.exe"
        unix_python = AI_ROOT / ".venv" / "bin" / "python"
        self.python = windows_python if os.name == "nt" else unix_python
        self.script = AI_ROOT / "worker.py"
        self.config = AI_ROOT / "guardianeye.local.yaml"
        guardian_root = os.environ.get("SDAI_GUARDIANEYE_ROOT", "").strip()
        self.guardian_root = Path(guardian_root).expanduser() if guardian_root else None
        self.host = "127.0.0.1"
        self.port: int | None = None
        self.token = secrets.token_urlsafe(32)
        self.process: subprocess.Popen | None = None
        self.last_error: str | None = None
        self._lifecycle_lock = threading.RLock()

    @property
    def base_url(self) -> str:
        if self.port is None:
            raise AIWorkerError(503, "AI inference worker has not started")
        return f"http://{self.host}:{self.port}"

    def start(self) -> None:
        with self._lifecycle_lock:
            if self.process is not None and self.process.poll() is None:
                return
            if not self.python.is_file():
                self.last_error = (
                    f"AI Python environment not found at {self.python}. "
                    "Create ai_runtime/.venv and install the AI runtime dependencies."
                )
                return
            if not self.script.is_file():
                self.last_error = f"AI worker script is missing: {self.script}"
                return
            if self.guardian_root is None:
                self.last_error = "SDAI_GUARDIANEYE_ROOT is not set in the backend process environment"
                return
            if not self.guardian_root.is_dir():
                self.last_error = f"GuardianEye checkout does not exist: {self.guardian_root}"
                return
            if not self.config.is_file():
                self.last_error = (
                    f"GuardianEye runtime config is missing: {self.config}. "
                    "Create it from the local GuardianEye config and set fallback_model_name to null."
                )
                return
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind((self.host, 0))
                self.port = int(probe.getsockname()[1])

            env = os.environ.copy()
            env["GUARDIANEYE_CONFIG"] = str(self.config)
            env["SDAI_GUARDIANEYE_ROOT"] = str(self.guardian_root)
            env["PYTHONPATH"] = str(self.guardian_root)
            env["SDAI_AI_WORKER_TOKEN"] = self.token
            env["SDAI_AI_WORKER_HOST"] = self.host
            env["SDAI_AI_WORKER_PORT"] = str(self.port)
            log_path = PROJECT_ROOT / "backend" / "data" / "ai_runtime.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                with log_path.open("ab") as log_file:
                    kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}
                    self.process = subprocess.Popen(
                        [str(self.python), str(self.script)],
                        cwd=str(PROJECT_ROOT),
                        env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=log_file,
                        stderr=subprocess.STDOUT,
                        **kwargs,
                    )
                self.last_error = None
            except OSError as exc:
                self.process = None
                self.last_error = f"Could not start AI worker: {exc}"

    def _request(
        self,
        method: str,
        path: str,
        body: bytes | None = None,
        content_type: str = "application/json",
        headers: dict[str, str] | None = None,
        timeout: float = 1.0,
    ) -> dict:
        if self.process is None:
            raise AIWorkerError(503, self.last_error or "AI inference worker has not started")
        if self.process.poll() is not None:
            raise AIWorkerError(
                503,
                self.last_error or f"AI inference worker exited with code {self.process.returncode}",
            )
        request_headers = {"Content-Type": content_type, "Connection": "close"}
        if path != "/health":
            request_headers["X-Sookshma-Worker-Token"] = self.token
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            headers=request_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            try:
                message = json.loads(exc.read()).get("detail", "AI worker request failed")
            except (json.JSONDecodeError, AttributeError):
                message = "AI worker request failed"
            raise AIWorkerError(exc.code, str(message)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise AIWorkerError(503, "Local AI inference service is unavailable") from exc

    def status(self) -> dict:
        if self.process is None:
            return {"status": "unavailable", "detail": self.last_error or "AI worker has not started"}
        if self.process.poll() is not None:
            return {
                "status": "unavailable",
                "detail": f"AI worker exited with code {self.process.returncode}; see backend/data/ai_runtime.log",
            }
        try:
            return self._request("GET", "/health", timeout=0.5)
        except AIWorkerError:
            return {"status": "initializing", "detail": "Loading local YOLO, GRU and CNN-LSTM checkpoints"}

    def ensure_ready(self, timeout: float = 25.0, require_video: bool = False) -> dict:
        self.start()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.status()
            if status.get("status") == "ready":
                if require_video and status.get("video_classifier") != "ready":
                    detail = status.get("video_detail") or "CNN-LSTM checkpoint did not load"
                    raise AIWorkerError(503, f"GuardianEye CNN-LSTM is unavailable: {detail}")
                return status
            if status.get("status") == "unavailable":
                raise AIWorkerError(503, status.get("detail", "AI inference is unavailable"))
            time.sleep(0.1)
        raise AIWorkerError(503, "Local AI models are still initializing")

    def start_session(self, session_id: str, threshold: float, verification_seconds: float) -> dict:
        body = json.dumps({
            "session_id": session_id,
            "threshold": threshold,
            "verification_seconds": verification_seconds,
        }).encode("utf-8")
        return self._request("POST", "/sessions", body, timeout=2.0)

    def process_frame(self, session_id: str, jpeg: bytes, timestamp: float) -> dict:
        return self._request(
            "POST",
            f"/sessions/{session_id}/frames",
            jpeg,
            "image/jpeg",
            {"X-Frame-Timestamp": repr(timestamp)},
            timeout=8.0,
        )

    def stop_session(self, session_id: str) -> dict:
        return self._request("DELETE", f"/sessions/{session_id}", timeout=2.0)

    def analyze_video(self, video: bytes, threshold: float, verification_seconds: float) -> dict:
        # Worker startup is asynchronous during FastAPI lifespan. Wait here so
        # a valid upload is not mistaken for missing inference just because
        # the model process has not finished loading yet.
        self.ensure_ready(timeout=120.0, require_video=True)
        return self._request(
            "POST",
            "/analyze-video",
            video,
            "application/octet-stream",
            {
                "X-Fall-Threshold": repr(threshold),
                "X-Verification-Seconds": repr(verification_seconds),
            },
            timeout=300.0,
        )

    def close(self) -> None:
        with self._lifecycle_lock:
            process = self.process
            self.process = None
            if process is None or process.poll() is not None:
                return
            process.terminate()
            try:
                process.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2.0)


ai_worker_client = AIWorkerClient()
