import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import jwt
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import StaticPool

from app.core.config import JWT_ALGORITHM, JWT_SECRET
from app.core.security import create_access_token, hash_password, verify_password, decode_access_token
from app.db.session import Base, enable_sqlite_foreign_keys
from app.models import Alert, AnalysisHistory, Hospital, User
from app.repositories import (
    ensure_user_settings,
    flatten_settings,
    list_alert_records,
    list_analysis_records,
    persist_settings,
    save_analysis_and_alert,
    summarize_analyses,
)
from app.services.live_monitoring import LiveMonitoringService, LiveSession


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        from sqlalchemy import event

        event.listen(self.engine, "connect", enable_sqlite_foreign_keys)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        with self.Session() as db:
            self.hospital = Hospital(name="Test Hospital")
            db.add(self.hospital)
            db.flush()
            self.user = User(
                username="phase2-test-user",
                password_hash=hash_password("test-password"),
                display_name="Test User",
                role="Admin",
                hospital_id=self.hospital.id,
            )
            db.add(self.user)
            db.flush()
            ensure_user_settings(db, self.user.id)
            db.commit()
            self.user_id = self.user.id
            self.hospital_id = self.hospital.id

    def tearDown(self):
        self.engine.dispose()

    def test_expected_tables_and_foreign_key_enforcement(self):
        tables = set(inspect(self.engine).get_table_names())
        self.assertTrue({"users", "hospitals", "alerts", "analysis_history", "user_settings"}.issubset(tables))
        with self.engine.connect() as connection:
            self.assertEqual(connection.scalar(text("PRAGMA foreign_keys")), 1)

    def test_password_is_hashed_and_jwt_expires(self):
        stored_hash = hash_password("test-password")
        self.assertNotEqual(stored_hash, "test-password")
        self.assertTrue(verify_password("test-password", stored_hash))
        self.assertFalse(verify_password("wrong-password", stored_hash))
        claims = decode_access_token(create_access_token(self.user_id, "phase2-test-user"))
        self.assertEqual(claims["sub"], str(self.user_id))
        expired = jwt.encode(
            {"sub": str(self.user_id), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
            JWT_SECRET,
            algorithm=JWT_ALGORITHM,
        )
        with self.assertRaises(jwt.ExpiredSignatureError):
            decode_access_token(expired)

    def test_analysis_alerts_and_settings_persist_across_sessions(self):
        now = datetime.now(timezone.utc)
        with self.Session() as db:
            user = db.get(User, self.user_id)
            analysis = save_analysis_and_alert(
                db,
                user,
                "fall-demo.mp4",
                "upload",
                "Fall",
                0.92,
                "mock-fusion-v1",
                True,
            )
            analysis_id = analysis.id
            updated = persist_settings(db, self.user_id, {
                "threshold": 0.81,
                "verification_seconds": 3.0,
                "alerts_enabled": True,
                "save_history": True,
            })
            self.assertEqual(updated["threshold"], 0.81)

        # Reopen a new ORM session against the same SQLite file.
        with self.Session() as db:
            alerts = list_alert_records(
                db,
                self.user_id,
                event_type="Fall Detected",
                start=now - timedelta(minutes=1),
                end=now + timedelta(minutes=1),
            )
            analyses = list_analysis_records(db, self.user_id)
            settings = flatten_settings(ensure_user_settings(db, self.user_id))
            summary = summarize_analyses(db, self.user_id, now - timedelta(minutes=1), now + timedelta(minutes=1))
            alert = alerts[0]
            self.assertEqual(len(alerts), 1)
            self.assertEqual(alert.user_id, self.user_id)
            self.assertEqual(alert.hospital_id, self.hospital_id)
            self.assertEqual(analyses[0].id, analysis_id)
            self.assertEqual(analyses[0].source_filename, "fall-demo.mp4")
            self.assertEqual(settings["threshold"], 0.81)
            self.assertEqual(settings["verification_seconds"], 3.0)
            self.assertEqual(summary, {
                "total_events": 1,
                "fall_alerts": 1,
                "normal_activity": 0,
                "today_events": 1,
                "today_falls": 1,
                "today_normal": 0,
            })

    def test_confirmed_alert_filter_includes_upload_and_live_ai_but_excludes_mock(self):
        cases = (
            ("upload-fall.mp4", "upload", "GuardianEye Hybrid"),
            ("live:session:event", "live", "GuardianEye Hybrid"),
            ("Falling.mp4", "demo", "mock-fusion-v1"),
        )
        with self.Session() as db:
            user = db.get(User, self.user_id)
            for source, analysis_type, model in cases:
                save_analysis_and_alert(
                    db,
                    user,
                    source,
                    analysis_type,
                    "Fall",
                    0.91,
                    model,
                    True,
                )

        with self.Session() as db:
            alerts = list_alert_records(db, self.user_id, confirmed_only=True)

        self.assertEqual({alert.source_reference for alert in alerts}, {"upload-fall.mp4", "live:session:event"})

    def test_user_settings_are_separate(self):
        with self.Session() as db:
            second_user = User(
                username="second-test-user",
                password_hash=hash_password("other-password"),
                display_name="Second User",
                hospital_id=self.hospital_id,
            )
            db.add(second_user)
            db.flush()
            second_id = second_user.id
            ensure_user_settings(db, second_id)
            persist_settings(db, second_id, {
                "threshold": 0.55,
                "verification_seconds": 2.0,
                "alerts_enabled": False,
                "save_history": False,
            })
            first = flatten_settings(ensure_user_settings(db, self.user_id))
            second = flatten_settings(ensure_user_settings(db, second_id))
            self.assertEqual(first["threshold"], 0.7)
            self.assertEqual(second["threshold"], 0.55)

    def test_confirmed_live_event_persists_once_and_survives_service_replay(self):
        with self.Session() as db:
            user = db.get(User, self.user_id)
            session = LiveSession("session-one", self.user_id)
            result = {
                "event_state": "ALERTED",
                "score_kind": "sequence",
                "timestamp_seconds": 3.25,
                "observed_fps": 16.0,
            }
            LiveMonitoringService._persist_confirmed_event(db, user, session, "event-one", 0.93, result, True)
            # A retried HTTP frame and a reconstructed in-memory session both
            # resolve to the same database identity.
            LiveMonitoringService._persist_confirmed_event(db, user, session, "event-one", 0.93, result, True)
            LiveMonitoringService._persist_confirmed_event(
                db, user, LiveSession("session-one", self.user_id), "event-one", 0.93, result, True
            )
            self.assertEqual(db.query(AnalysisHistory).filter_by(analysis_type="live").count(), 1)
            self.assertEqual(db.query(Alert).filter_by(event_type="Fall Detected").count(), 1)
            saved = db.query(AnalysisHistory).filter_by(analysis_type="live").one()
            self.assertEqual(saved.model_name, "GuardianEye Skeleton GRU")
            self.assertEqual(saved.confidence, 0.93)

    def test_live_database_error_does_not_break_frame_inference(self):
        worker = SimpleNamespace(process_frame=Mock(return_value={
            "confirmed_event": True,
            "incident_event_id": "event-db-error",
            "incident_score": 0.91,
            "event_state": "ALERTED",
        }))
        service = LiveMonitoringService(worker)
        session = LiveSession("session-db-error", self.user_id)
        service._sessions[session.session_id] = session
        db = SimpleNamespace(rollback=Mock())
        user = SimpleNamespace(id=self.user_id)
        with patch.object(service, "_persist_confirmed_event", side_effect=SQLAlchemyError("database unavailable")):
            result = service.process_frame(user, session.session_id, b"jpeg", 1.0, db)
        self.assertEqual(result["persistence_status"], "database_unavailable")
        self.assertTrue(result["confirmed_event"])
        db.rollback.assert_called_once_with()

    def test_live_backend_receive_rate_counts_session_frames(self):
        worker = SimpleNamespace(process_frame=Mock(side_effect=lambda *_args: {"confirmed_event": False}))
        service = LiveMonitoringService(worker)
        session = LiveSession("session-rate", self.user_id)
        service._sessions[session.session_id] = session
        user = SimpleNamespace(id=self.user_id)
        db = SimpleNamespace()
        first = service.process_frame(user, session.session_id, b"jpeg", 1.0, db)
        second = service.process_frame(user, session.session_id, b"jpeg", 1.1, db)
        self.assertEqual(first["backend_received_frames"], 1)
        self.assertIsNone(first["backend_receive_fps"])
        self.assertEqual(second["backend_received_frames"], 2)
        self.assertGreater(second["backend_receive_fps"], 0)


if __name__ == "__main__":
    unittest.main()
