from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class UserResponse(BaseModel):
    username: str
    name: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class PredictionRequest(BaseModel):
    source: str = Field(default="demo", min_length=1, max_length=255)
    scenario: str = Field(default="normal", min_length=1, max_length=32)


class PredictionResult(BaseModel):
    analysis_id: int | None = None
    label: str
    confidence: float | None = Field(default=None, ge=0, le=1)
    model: str
    source: str
    created_at: datetime
    note: str
    prediction_type: str = "mock"
    processing: "VideoProcessingResult | None" = None
    inference: dict | None = None


class VideoMetadata(BaseModel):
    original_filename: str
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    total_frames: int | None = None
    duration_seconds: float | None = None
    codec: str | None = None


class ExtractedFrame(BaseModel):
    frame_index: int
    timestamp_seconds: float
    preview_data_url: str


class VideoProcessingResult(BaseModel):
    status: str
    processed_at: datetime
    metadata: VideoMetadata
    extracted_frame_count: int
    frame_timestamps: list[float]
    processing_duration_seconds: float
    errors: list[str] = Field(default_factory=list)
    frames: list[ExtractedFrame] = Field(default_factory=list)


class CameraFrameAck(BaseModel):
    status: str = "accepted"
    size_bytes: int
    received_at: datetime


class MonitoringStatusResponse(BaseModel):
    status: str
    detail: str | None = None
    pose_model: str | None = None
    pose_device: str | None = None
    pose_scorer: str | None = None
    gru_model: str | None = None
    gru_device: str | None = None
    target_fps: float | None = None
    sequence_length: int | None = None
    minimum_frames: int | None = None
    video_classifier: str | None = None
    video_detail: str | None = None
    fusion: str | None = None


class MonitoringSessionResponse(BaseModel):
    status: str
    session_id: str
    target_fps: float | None = None
    ai_status: str | None = None
    worker_reset: bool | None = None


class LivePoseResponse(BaseModel):
    frame_width: int
    frame_height: int
    person_detected: bool
    person_count: int
    bbox: list[float] | None = None
    keypoints: list[list[float] | None] | None = None
    keypoint_confidence: list[float] | None = None
    track_id: int | None = None
    keypoint_names: list[str]
    skeleton_edges: list[list[int]] = Field(default_factory=list)


class LiveFrameResponse(BaseModel):
    status: str
    timestamp_seconds: float
    activity_status: str
    event_state: str
    fall_score: float | None = Field(default=None, ge=0, le=1)
    video_score: float | None = Field(default=None, ge=0, le=1)
    fused_score: float | None = Field(default=None, ge=0, le=1)
    fusion_method: str | None = None
    contributing_branches: list[str] = Field(default_factory=list)
    video_branch_status: str | None = None
    video_window_start_seconds: float | None = None
    video_window_end_seconds: float | None = None
    score_kind: str | None = None
    score_interpretation: str | None = None
    confirmed_event: bool
    incident_event_id: str | None = None
    incident_score: float | None = Field(default=None, ge=0, le=1)
    incident_raised_now: bool
    pose_status: str
    pose: LivePoseResponse
    sequence_frames: int
    minimum_frames: int
    sequence_length: int
    sequence_duration_seconds: float
    expected_sequence_duration_seconds: float
    target_fps: float
    observed_fps: float | None = None
    backend_receive_fps: float | None = None
    backend_received_frames: int | None = None
    cadence_valid: bool
    last_gap_seconds: float | None = None
    repetition_count: int
    repetitive_motion: bool
    processing_ms: float
    inference_fps: float | None = None
    pose_inference_ms: float | None = None
    video_inference_ms: float | None = None
    fusion_decision_ms: float | None = None
    persistence_status: str | None = None


class AlertResponse(BaseModel):
    id: int
    type: str
    confidence: float = Field(ge=0, le=1)
    created_at: datetime
    source: str | None = None
    alert_status: str


class AnalysisHistoryResponse(BaseModel):
    id: int
    source_filename: str
    analysis_type: str
    prediction_result: str
    confidence: float = Field(ge=0, le=1)
    processing_status: str
    processing_details: dict | None = None
    model: str
    created_at: datetime


class AnalysisSummaryResponse(BaseModel):
    total_events: int
    fall_alerts: int
    normal_activity: int
    today_events: int
    today_falls: int
    today_normal: int


class DetectionSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: float = Field(default=0.7, ge=0.4, le=0.95)
    verification_seconds: float = Field(default=2.5, ge=1, le=5)
    alerts_enabled: bool = True
    save_history: bool = True
