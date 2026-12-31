import asyncio
import io
import shutil
import struct
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from fastapi import HTTPException
from fastapi.dependencies.utils import get_dependant
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import Base, enable_sqlite_foreign_keys, ensure_analysis_processing_details
from app.models import AnalysisHistory, Hospital, User
from app.routers.auth import current_user
from app.routers.analysis import upload
from app.schemas import AnalysisHistoryResponse
from app.services.video_processing import VideoProcessingError, process_video
from starlette.datastructures import UploadFile


def make_video(path: Path, frames: int = 12) -> None:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        return tag + struct.pack("<I", len(payload)) + payload + (b"\0" if len(payload) % 2 else b"")

    def listing(tag: bytes, payload: bytes) -> bytes:
        return chunk(b"LIST", tag + payload)

    image_frames = []
    for index in range(frames):
        frame = np.zeros((64, 96, 3), dtype=np.uint8)
        cv2.rectangle(frame, (index * 2, 10), (index * 2 + 15, 30), (0, 200, 40), -1)
        ok, encoded = cv2.imencode(".jpg", frame)
        if not ok:
            raise RuntimeError("OpenCV JPEG encoder is not available")
        image_frames.append(chunk(b"00dc", encoded.tobytes()))

    avih = struct.pack("<IIIIIIIIII4I", 83_333, 0, 0, 0x10, frames, 0, 1, 0, 96, 64, 0, 0, 0, 0)
    strh = struct.pack("<4s4sIHHIIIIIIIIhhhh", b"vids", b"MJPG", 0, 0, 0, 0, 1, 12, 0, frames, 0, 0xFFFFFFFF, 0, 0, 0, 96, 64)
    strf = struct.pack("<IiiHH4sIiiII", 40, 96, 64, 1, 24, b"MJPG", 96 * 64 * 3, 0, 0, 0, 0)
    stream_list = listing(b"strl", chunk(b"strh", strh) + chunk(b"strf", strf))
    header_list = listing(b"hdrl", chunk(b"avih", avih) + stream_list)
    media_list = listing(b"movi", b"".join(image_frames))
    avi_body = b"AVI " + header_list + media_list
    path.write_bytes(b"RIFF" + struct.pack("<I", len(avi_body)) + avi_body)


class VideoProcessingTests(unittest.TestCase):
    def setUp(self):
        test_temp_root = Path(__file__).resolve().parents[1] / ".tmp"
        test_temp_root.mkdir(parents=True, exist_ok=True)
        self.root = test_temp_root / f"video-tests-{uuid.uuid4().hex}"
        self.root.mkdir()
        self.video_path = self.root / "generated.avi"
        make_video(self.video_path)
        self.frames_dir = self.root / "processing"
        self.frames_dir.mkdir()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_metadata_sampling_limit_timestamps_and_cleanup(self):
        with patch("app.services.video_processing.VIDEO_PROCESSING_DIR", self.frames_dir), \
             patch("app.services.video_processing.VIDEO_SAMPLE_INTERVAL", 2), \
             patch("app.services.video_processing.VIDEO_MAX_EXTRACTED_FRAMES", 3):
            result = process_video(self.video_path, "input.avi")
        self.assertEqual(result.status, "completed")
        self.assertIsNotNone(result.processed_at.tzinfo)
        self.assertEqual(result.metadata.original_filename, "input.avi")
        self.assertEqual((result.metadata.width, result.metadata.height), (96, 64))
        self.assertAlmostEqual(result.metadata.fps, 12.0, delta=1)
        self.assertEqual(result.metadata.total_frames, 12)
        self.assertAlmostEqual(result.metadata.duration_seconds, 1.0, delta=0.1)
        self.assertEqual(result.extracted_frame_count, 3)
        self.assertEqual(result.frame_timestamps, [0.0, round(4 / result.metadata.fps, 3), round(8 / result.metadata.fps, 3)])
        self.assertGreaterEqual(result.processing_duration_seconds, 0)
        self.assertEqual(list(self.frames_dir.iterdir()), [])

    def test_corrupt_video_is_rejected_and_temp_processing_is_cleaned(self):
        corrupt = self.root / "corrupt.avi"
        corrupt.write_bytes(b"not a video")
        with patch("app.services.video_processing.VIDEO_PROCESSING_DIR", self.frames_dir):
            with self.assertRaises(VideoProcessingError):
                process_video(corrupt, "corrupt.avi")
        self.assertEqual(list(self.frames_dir.iterdir()), [])

    def test_existing_sqlite_analysis_table_gets_nullable_column_without_losing_rows(self):
        engine = create_engine("sqlite://")
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE analysis_history (id INTEGER PRIMARY KEY, source_filename VARCHAR(255) NOT NULL)"))
            connection.execute(text("INSERT INTO analysis_history (id, source_filename) VALUES (7, 'legacy.avi')"))
        ensure_analysis_processing_details(engine)
        with engine.connect() as connection:
            row = connection.execute(text("SELECT id, source_filename, processing_details FROM analysis_history")).one()
        self.assertEqual((row.id, row.source_filename, row.processing_details), (7, "legacy.avi", None))
        engine.dispose()

    def test_upload_validation_auth_and_database_history(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        from sqlalchemy import event
        event.listen(engine, "connect", enable_sqlite_foreign_keys)
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        with Session() as db:
            hospital = Hospital(name="Video Test Hospital")
            db.add(hospital)
            db.flush()
            user = User(username="video-test", password_hash="unused", display_name="Video Test", hospital_id=hospital.id)
            db.add(user)
            db.commit()
            user_id = user.id

        with Session() as db:
            user = db.get(User, user_id)
        upload_dir = self.root / "uploads"
        try:
            with patch("app.routers.analysis.VIDEO_UPLOAD_DIR", upload_dir), \
                 patch("app.services.video_processing.VIDEO_PROCESSING_DIR", self.frames_dir), \
                 patch("app.services.video_processing.VIDEO_SAMPLE_INTERVAL", 2), \
                 patch("app.services.video_processing.VIDEO_MAX_EXTRACTED_FRAMES", 3), \
                 patch("app.routers.analysis.ai_worker_client.analyze_video", return_value={
                     "label": "Uncertain", "state": "insufficient_valid_temporal_data", "score": None,
                     "processed_frames": 12, "person_frames": 0, "scored_frames": 0,
                     "inference_config": {
                         "gru_score_threshold": 0.7,
                         "temporal_persistence_seconds": 2.5,
                         "minimum_valid_pose_coverage": 0.75,
                         "target_sampling_fps": 16.0,
                         "model_config_version": {"yolo_model": "local-yolo.pt", "gru_model": "local-gru"},
                     },
                 }) as ai_video:
                bad = UploadFile(file=io.BytesIO(b"x"), filename="bad.txt")
                with self.assertRaises(HTTPException) as bad_error:
                    asyncio.run(upload(bad, user, Session()))
                self.assertEqual(bad_error.exception.status_code, 415)

                empty = UploadFile(file=io.BytesIO(b""), filename="empty.avi")
                with Session() as db, self.assertRaises(HTTPException) as empty_error:
                    asyncio.run(upload(empty, user, db))
                self.assertEqual(empty_error.exception.status_code, 422)

                broken = UploadFile(file=io.BytesIO(b"invalid"), filename="broken.avi")
                with Session() as db, self.assertRaises(HTTPException) as broken_error:
                    asyncio.run(upload(broken, user, db))
                self.assertEqual(broken_error.exception.status_code, 422)

                oversized = UploadFile(file=io.BytesIO(b"too large"), filename="large.avi")
                with patch("app.routers.analysis.MAX_VIDEO_UPLOAD_BYTES", 4), Session() as db, self.assertRaises(HTTPException) as size_error:
                    asyncio.run(upload(oversized, user, db))
                self.assertEqual(size_error.exception.status_code, 413)

                payload = self.video_path.read_bytes()
                valid = UploadFile(file=io.BytesIO(payload), filename="../safe-name.avi")
                with Session() as db:
                    result = asyncio.run(upload(valid, user, db))
                self.assertEqual(result.prediction_type, "ai")
                self.assertEqual(result.label, "Uncertain")
                ai_video.assert_called_once()
                self.assertEqual(ai_video.call_args.args[1:], (0.7, 2.5))
                self.assertEqual(result.processing.extracted_frame_count, 3)
                self.assertTrue(result.processing.frames[0].preview_data_url.startswith("data:image/jpeg;base64,"))
                self.assertEqual(list(upload_dir.iterdir()), [])
                self.assertEqual(list(self.frames_dir.iterdir()), [])

                with Session() as db:
                    record = db.scalar(select(AnalysisHistory))
                    self.assertEqual(record.source_filename, "safe-name.avi")
                    self.assertEqual(record.processing_details["video"]["extracted_frame_count"], 3)
                    self.assertEqual(record.processing_details["inference"]["state"], "insufficient_valid_temporal_data")
                    self.assertEqual(record.processing_details["inference"]["inference_config"]["gru_score_threshold"], 0.7)
                    self.assertEqual(record.processing_details["inference"]["inference_config"]["temporal_persistence_seconds"], 2.5)
                    self.assertEqual(record.processing_details["inference"]["inference_config"]["target_sampling_fps"], 16.0)
                    self.assertEqual(record.processing_status, "completed")
                    history_response = AnalysisHistoryResponse(
                        id=record.id,
                        source_filename=record.source_filename,
                        analysis_type=record.analysis_type,
                        prediction_result=record.prediction_result,
                        confidence=record.confidence,
                        processing_status=record.processing_status,
                        processing_details=record.processing_details,
                        model=record.model_name,
                        created_at=record.created_at,
                    )
                    self.assertEqual(history_response.processing_details["video"]["status"], "completed")
        finally:
            engine.dispose()

    def test_upload_requires_authentication(self):
        dependency_tree = get_dependant(path="/api/analysis/upload", call=upload)
        self.assertTrue(any(dependency.call is current_user for dependency in dependency_tree.dependencies))


if __name__ == "__main__":
    unittest.main()
