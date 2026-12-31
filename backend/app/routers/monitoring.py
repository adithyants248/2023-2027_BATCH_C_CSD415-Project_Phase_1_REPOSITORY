import cv2
import numpy as np
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import MAX_CAMERA_FRAME_BYTES, MAX_CAMERA_FRAME_DIMENSION
from app.db.session import get_db
from app.models import User
from app.repositories import ensure_user_settings, flatten_settings
from app.routers.auth import current_user
from app.schemas import LiveFrameResponse, MonitoringSessionResponse, MonitoringStatusResponse
from app.services.ai_worker_client import AIWorkerError, ai_worker_client
from app.services.live_monitoring import live_monitoring_service

router = APIRouter()
JPEG_START_OF_FRAME_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def jpeg_dimensions(frame: bytes | bytearray) -> tuple[int, int] | None:
    offset = 2
    while offset < len(frame):
        if frame[offset] != 0xFF:
            return None
        while offset < len(frame) and frame[offset] == 0xFF:
            offset += 1
        if offset >= len(frame):
            return None
        marker = frame[offset]
        offset += 1
        if marker in {0xD8, 0x01, *range(0xD0, 0xD8)}:
            continue
        if marker in {0xD9, 0xDA} or offset + 2 > len(frame):
            return None
        segment_length = int.from_bytes(frame[offset:offset + 2], "big")
        if segment_length < 2 or offset + segment_length > len(frame):
            return None
        if marker in JPEG_START_OF_FRAME_MARKERS:
            if segment_length < 7:
                return None
            height = int.from_bytes(frame[offset + 3:offset + 5], "big")
            width = int.from_bytes(frame[offset + 5:offset + 7], "big")
            return (width, height) if width > 0 and height > 0 else None
        offset += segment_length
    return None


@router.get("/status", response_model=MonitoringStatusResponse)
def monitoring_status(_user: User = Depends(current_user)) -> dict:
    return live_monitoring_service.status()


@router.post("/sessions", response_model=MonitoringSessionResponse, status_code=201)
def start_monitoring(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict:
    settings = flatten_settings(ensure_user_settings(db, user.id))
    try:
        return live_monitoring_service.start_session(user.id, settings)
    except AIWorkerError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.delete("/sessions/{session_id}", response_model=MonitoringSessionResponse)
def stop_monitoring(
    session_id: str,
    user: User = Depends(current_user),
) -> dict:
    try:
        return live_monitoring_service.stop_session(user.id, session_id)
    except AIWorkerError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post("/frame", response_model=LiveFrameResponse)
async def receive_camera_frame(
    request: Request,
    session_id: str = Header(alias="X-Monitoring-Session-Id", min_length=1, max_length=80),
    frame_timestamp: float = Header(alias="X-Frame-Timestamp", ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict:
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "image/jpeg":
        raise HTTPException(status_code=415, detail="Camera frames must use image/jpeg content type")

    declared_length = request.headers.get("content-length")
    if declared_length:
        try:
            if int(declared_length) > MAX_CAMERA_FRAME_BYTES:
                raise HTTPException(status_code=413, detail="Camera frame exceeds the configured size limit")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header") from None

    frame_bytes = bytearray()
    async for chunk in request.stream():
        if len(frame_bytes) + len(chunk) > MAX_CAMERA_FRAME_BYTES:
            raise HTTPException(status_code=413, detail="Camera frame exceeds the configured size limit")
        frame_bytes.extend(chunk)

    if not frame_bytes:
        raise HTTPException(status_code=422, detail="Camera frame is empty")
    if len(frame_bytes) < 4 or not frame_bytes.startswith(b"\xff\xd8") or not frame_bytes.endswith(b"\xff\xd9"):
        raise HTTPException(status_code=422, detail="Camera frame is not a complete JPEG image")

    dimensions = jpeg_dimensions(frame_bytes)
    if dimensions is None:
        raise HTTPException(status_code=422, detail="Camera frame has an invalid JPEG header")
    width, height = dimensions
    if width > MAX_CAMERA_FRAME_DIMENSION or height > MAX_CAMERA_FRAME_DIMENSION:
        raise HTTPException(status_code=413, detail="Camera frame dimensions exceed the configured limit")

    try:
        encoded = np.frombuffer(frame_bytes, dtype=np.uint8)
        image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    except cv2.error:
        image = None
    if image is None or image.size == 0:
        raise HTTPException(status_code=422, detail="Camera frame could not be decoded as JPEG")
    if image.shape[1] > MAX_CAMERA_FRAME_DIMENSION or image.shape[0] > MAX_CAMERA_FRAME_DIMENSION:
        raise HTTPException(status_code=413, detail="Decoded camera frame dimensions exceed the configured limit")
    try:
        return await run_in_threadpool(
            live_monitoring_service.process_frame,
            user,
            session_id,
            bytes(frame_bytes),
            frame_timestamp,
            db,
        )
    except AIWorkerError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
