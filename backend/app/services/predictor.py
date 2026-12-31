"""Model boundary: replace predict_mock with GRU/CNN-LSTM/fusion inference later."""
from datetime import datetime, timezone
from app.schemas import PredictionResult, PredictionRequest

MODEL_BACKEND = "mock-fusion-v1"


def predict_mock(request: PredictionRequest) -> PredictionResult:
    is_fall = request.scenario.lower() in {"fall", "falling"}
    return PredictionResult(
        label="Fall" if is_fall else "Normal",
        confidence=0.92 if is_fall else 0.08,
        model=MODEL_BACKEND,
        source=request.source,
        created_at=datetime.now(timezone.utc),
        note="Mock demonstration prediction; not a clinical assessment.",
    )
