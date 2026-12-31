import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import MAX_VIDEO_UPLOAD_BYTES, VIDEO_UPLOAD_DIR
from app.db.session import get_db
from app.models import User
from app.repositories import as_utc, ensure_user_settings, flatten_settings, list_analysis_records, summarize_analyses
from app.routers.auth import current_user
from app.schemas import AnalysisHistoryResponse, AnalysisSummaryResponse, PredictionRequest, PredictionResult
from app.services.analysis import run_mock_analysis, save_ai_video_analysis
from app.services.ai_worker_client import AIWorkerError, ai_worker_client
from app.services.video_processing import VideoProcessingError, process_video

router = APIRouter()
ALLOWED_EXTENSIONS = {".mp4", ".avi", ".mov", ".webm", ".mkv"}
logger = logging.getLogger(__name__)


@router.post("/predict", response_model=PredictionResult)
def predict(
    payload: PredictionRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> PredictionResult:
    return run_mock_analysis(db, user, payload, analysis_type="demo")


@router.post("/upload", response_model=PredictionResult)
async def upload(
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> PredictionResult:
    original_name = Path(file.filename or "video").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        await file.close()
        raise HTTPException(status_code=415, detail="Upload a supported MP4, AVI, MOV, WebM, or MKV video")

    VIDEO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    saved_path = VIDEO_UPLOAD_DIR / f"{uuid.uuid4().hex}{extension}"
    size = 0
    try:
        with saved_path.open("xb") as destination:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_VIDEO_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail=f"Video must be {MAX_VIDEO_UPLOAD_BYTES // (1024 * 1024)} MB or smaller")
                destination.write(chunk)
        if size == 0:
            raise HTTPException(status_code=422, detail="The uploaded video is empty")
        try:
            processing = await run_in_threadpool(process_video, saved_path, original_name[:255])
        except VideoProcessingError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        except Exception as error:
            logger.exception("Unexpected local video processing failure")
            raise HTTPException(status_code=422, detail="The video could not be decoded. Check that it is complete and readable.") from error

        settings = flatten_settings(ensure_user_settings(db, user.id))
        try:
            inference = await run_in_threadpool(
                lambda: ai_worker_client.analyze_video(
                    saved_path.read_bytes(),
                    float(settings.get("threshold", 0.7)),
                    float(settings.get("verification_seconds", 2.5)),
                )
            )
        except AIWorkerError as error:
            logger.warning("GuardianEye video inference is unavailable: %s", error)
            inference = {
                "label": "Uncertain",
                "state": "inference_unavailable",
                "error": str(error),
                "score": None,
                "processed_frames": 0,
                "person_frames": 0,
                "scored_frames": 0,
            }
        return save_ai_video_analysis(db, user, original_name, inference, processing)
    finally:
        await file.close()
        try:
            saved_path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not remove a temporary uploaded video", exc_info=True)


@router.get("/history", response_model=list[AnalysisHistoryResponse])
def analysis_history(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> list[AnalysisHistoryResponse]:
    records = list_analysis_records(db, user.id, limit=limit, offset=offset)
    return [
        AnalysisHistoryResponse(
            id=record.id,
            source_filename=record.source_filename,
            analysis_type=record.analysis_type,
            prediction_result=record.prediction_result,
            confidence=record.confidence,
            processing_status=record.processing_status,
            processing_details=record.processing_details,
            model=record.model_name,
            created_at=as_utc(record.created_at),
        )
        for record in records
    ]


@router.get("/summary", response_model=AnalysisSummaryResponse)
def analysis_summary(
    start: datetime | None = None,
    end: datetime | None = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> AnalysisSummaryResponse:
    if (start is None) != (end is None):
        raise HTTPException(status_code=422, detail="Both start and end timestamps are required")
    if start is None:
        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
    if as_utc(end) <= as_utc(start):
        raise HTTPException(status_code=422, detail="End timestamp must be later than start timestamp")
    return AnalysisSummaryResponse(**summarize_analyses(db, user.id, start, end))
