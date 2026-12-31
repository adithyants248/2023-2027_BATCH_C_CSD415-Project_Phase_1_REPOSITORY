from datetime import timezone

from sqlalchemy.orm import Session

from app.models import User
from app.repositories import ensure_user_settings, flatten_settings, save_analysis_and_alert
from app.schemas import PredictionRequest, PredictionResult, VideoProcessingResult
from app.services.predictor import predict_mock


def run_mock_analysis(
    db: Session,
    user: User,
    request: PredictionRequest,
    analysis_type: str,
    processing: VideoProcessingResult | None = None,
) -> PredictionResult:
    result = predict_mock(request)
    settings = flatten_settings(ensure_user_settings(db, user.id))
    history_enabled = bool(settings.get("save_history", True))
    history = save_analysis_and_alert(
        db=db,
        user=user,
        source_filename=request.source[:255],
        analysis_type=analysis_type,
        label=result.label,
        confidence=result.confidence,
        model_name=result.model,
        save_alert_history=history_enabled,
        processing_details=(processing.model_dump(mode="json", exclude={"frames"}) if processing else None),
    )
    result.analysis_id = history.id
    result.created_at = history.created_at.replace(tzinfo=timezone.utc)
    result.prediction_type = "mock"
    result.processing = processing
    return result


def save_ai_video_analysis(
    db: Session,
    user: User,
    source: str,
    inference: dict,
    processing: VideoProcessingResult,
) -> PredictionResult:
    label = inference.get("label")
    if label not in {"Fall", "Normal", "Uncertain"}:
        raise ValueError("AI worker returned an invalid video-analysis label")
    score = inference.get("score")
    confidence = float(score) if score is not None else None
    if confidence is not None and not 0 <= confidence <= 1:
        raise ValueError("AI worker returned an invalid model score")
    settings = flatten_settings(ensure_user_settings(db, user.id))
    history = save_analysis_and_alert(
        db=db,
        user=user,
        source_filename=source[:255],
        analysis_type="upload",
        label=label,
        confidence=confidence if confidence is not None else 0.0,
        model_name=(
            "GuardianEye Hybrid"
            if inference.get("fusion_method") == "meta"
            else "GuardianEye Skeleton GRU (pose-only fallback)"
        ),
        save_alert_history=bool(settings.get("save_history", True)) and label != "Uncertain",
        processing_details={
            "inference": inference,
            "video": processing.model_dump(mode="json", exclude={"frames"}),
        },
    )
    return PredictionResult(
        analysis_id=history.id,
        label=label,
        confidence=confidence,
        model=(
            "GuardianEye YOLO + Skeleton GRU + CNN-LSTM fusion"
            if inference.get("fusion_method") == "meta"
            else "GuardianEye YOLO + Skeleton GRU (CNN-LSTM unavailable or warming up)"
        ),
        source=source[:255],
        created_at=history.created_at.replace(tzinfo=timezone.utc),
        note=(
            f"Local GuardianEye inference with temporal verification; branches: {', '.join(inference.get('contributing_branches', [])) or 'none'}. Model scores are not clinical probabilities."
            if label != "Uncertain"
            else f"Insufficient valid inference data: {inference.get('state', 'unknown reason')}. No normal/fall classification was made."
        ),
        prediction_type="ai",
        processing=processing,
        inference=inference,
    )
