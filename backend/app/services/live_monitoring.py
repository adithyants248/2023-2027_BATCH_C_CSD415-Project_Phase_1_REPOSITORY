"""Authenticated live-session ownership and idempotent incident persistence."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import AnalysisHistory, User
from app.repositories import ensure_user_settings, flatten_settings, save_analysis_and_alert
from app.services.ai_worker_client import AIWorkerError, AIWorkerClient, ai_worker_client

log = logging.getLogger(__name__)


@dataclass
class LiveSession:
    session_id: str
    user_id: int
    save_history: bool = True
    persisted_events: set[str] = field(default_factory=set)
    frame_lock: threading.Lock = field(default_factory=threading.Lock)
    received_frames: int = 0
    received_times: deque[float] = field(default_factory=lambda: deque(maxlen=60))
    last_activity_at: float = field(default_factory=time.monotonic)


class LiveMonitoringService:
    SESSION_IDLE_TIMEOUT_SECONDS = 60.0

    def __init__(self, worker: AIWorkerClient = ai_worker_client):
        self.worker = worker
        self._sessions: dict[str, LiveSession] = {}
        self._lock = threading.RLock()

    def start(self) -> None:
        self.worker.start()

    def status(self) -> dict:
        return self.worker.status()

    def start_session(self, user_id: int, settings: dict) -> dict:
        self.worker.ensure_ready()
        session_id = uuid.uuid4().hex
        with self._lock:
            now = time.monotonic()
            expired = [
                existing_id for existing_id, existing in self._sessions.items()
                if now - existing.last_activity_at > self.SESSION_IDLE_TIMEOUT_SECONDS
            ]
            for expired_id in expired:
                try:
                    self.worker.stop_session(expired_id)
                except AIWorkerError:
                    self.worker.close()
                    self.worker.start()
                self._sessions.pop(expired_id, None)
            if any(session.user_id == user_id for session in self._sessions.values()):
                raise AIWorkerError(409, "This account already has an active monitoring session")
            try:
                worker_status = self.worker.start_session(
                    session_id,
                    float(settings.get("threshold", 0.7)),
                    float(settings.get("verification_seconds", 2.5)),
                )
            except AIWorkerError:
                raise
            self._sessions[session_id] = LiveSession(
                session_id,
                user_id,
                save_history=bool(settings.get("save_history", True)),
            )
        return {**worker_status, "ai_status": "ready"}

    def stop_session(self, user_id: int, session_id: str) -> dict:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None or session.user_id != user_id:
            raise AIWorkerError(404, "Monitoring session was not found")
        with session.frame_lock:
            try:
                result = self.worker.stop_session(session_id)
            except AIWorkerError:
                # The backend no longer accepts this session's frames. Restarting
                # the child also clears any stale worker-side tracker/session.
                self.worker.close()
                self.worker.start()
                result = {"status": "stopped", "session_id": session_id, "worker_reset": True}
            finally:
                with self._lock:
                    self._sessions.pop(session_id, None)
        return result

    def process_frame(
        self,
        user: User,
        session_id: str,
        jpeg: bytes,
        timestamp: float,
        db: Session,
    ) -> dict:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None or session.user_id != user.id:
            raise AIWorkerError(404, "Monitoring session was not found")
        with session.frame_lock:
            with self._lock:
                if self._sessions.get(session_id) is not session:
                    raise AIWorkerError(404, "Monitoring session was stopped")
                received_at = time.monotonic()
                session.last_activity_at = received_at
                session.received_frames += 1
                session.received_times.append(received_at)
            result = self.worker.process_frame(session_id, jpeg, timestamp)
            result["backend_received_frames"] = session.received_frames
            if len(session.received_times) >= 2:
                elapsed = session.received_times[-1] - session.received_times[0]
                result["backend_receive_fps"] = round((len(session.received_times) - 1) / elapsed, 2) if elapsed > 0 else None
            else:
                result["backend_receive_fps"] = None
            event_id = result.get("incident_event_id")
            score = result.get("incident_score")
            if result.get("confirmed_event") and event_id and score is not None:
                try:
                    self._persist_confirmed_event(
                        db, user, session, str(event_id), float(score), result, session.save_history
                    )
                    result["persistence_status"] = "saved" if session.save_history else "saved_without_alert_history"
                except SQLAlchemyError:
                    db.rollback()
                    log.exception("Could not persist confirmed live event session=%s event=%s", session_id, event_id)
                    result["persistence_status"] = "database_unavailable"
            return result

    @staticmethod
    def _persist_confirmed_event(
        db: Session,
        user: User,
        session: LiveSession,
        event_id: str,
        score: float,
        result: dict,
        save_history: bool,
    ) -> None:
        if event_id in session.persisted_events:
            return
        source = f"live:{session.session_id}:{event_id}"
        existing = db.scalar(
            select(AnalysisHistory.id).where(
                AnalysisHistory.user_id == user.id,
                AnalysisHistory.analysis_type == "live",
                AnalysisHistory.source_filename == source,
            )
        )
        if existing is None:
            save_analysis_and_alert(
                db=db,
                user=user,
                source_filename=source,
                analysis_type="live",
                label="Fall",
                confidence=max(0.0, min(1.0, score)),
                model_name=(
                    "GuardianEye Hybrid"
                    if result.get("fusion_method") == "meta"
                    else "GuardianEye Skeleton GRU"
                ),
                save_alert_history=save_history,
                processing_details={
                    "incident_event_id": event_id,
                    "event_state": result.get("event_state"),
                    "score_kind": result.get("score_kind"),
                    "confirmed_timestamp_seconds": result.get("timestamp_seconds"),
                    "input_fps": result.get("observed_fps"),
                    "monitoring_session_id": session.session_id,
                    "pose_score": result.get("fall_score"),
                    "video_score": result.get("video_score"),
                    "fused_score": result.get("fused_score"),
                    "fusion_method": result.get("fusion_method"),
                    "contributing_branches": result.get("contributing_branches", []),
                },
            )
        session.persisted_events.add(event_id)
        log.info("saved confirmed AI event session=%s event=%s existing=%s", session.session_id, event_id, existing is not None)

    def close(self) -> None:
        with self._lock:
            sessions = list(self._sessions.values())
        for session in sessions:
            try:
                self.worker.stop_session(session.session_id)
            except AIWorkerError:
                pass
        with self._lock:
            self._sessions.clear()
        self.worker.close()


live_monitoring_service = LiveMonitoringService()
