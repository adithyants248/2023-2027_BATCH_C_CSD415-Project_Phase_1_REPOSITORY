from types import SimpleNamespace
from unittest.mock import Mock

from app.services.analysis import save_ai_video_analysis


def test_unavailable_inference_does_not_store_a_fabricated_zero_score():
    db = Mock()
    result = save_ai_video_analysis(
        db=db,
        user=SimpleNamespace(id=7),
        source="sample.mp4",
        inference={
            "label": "Uncertain",
            "state": "inference_unavailable",
            "error": "AI Python environment is missing",
            "score": None,
        },
        processing=None,
    )

    assert result.label == "Uncertain"
    assert result.confidence is None
    assert result.analysis_id is None
    assert result.model == "GuardianEye inference unavailable"
    assert "AI Python environment is missing" in result.note
    db.commit.assert_not_called()
    db.add.assert_not_called()
