"""Local OpenCV decoding boundary, separate from all prediction logic."""
import base64
import logging
import math
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2

from app.core.config import VIDEO_MAX_EXTRACTED_FRAMES, VIDEO_PROCESSING_DIR, VIDEO_SAMPLE_INTERVAL
from app.schemas import ExtractedFrame, VideoMetadata, VideoProcessingResult

logger = logging.getLogger(__name__)


class VideoProcessingError(ValueError):
    """The supplied file could not be decoded as a usable video."""


def process_video(path: Path, original_filename: str) -> VideoProcessingResult:
    started = time.perf_counter()
    processing_id = uuid.uuid4().hex
    frame_dir = VIDEO_PROCESSING_DIR / processing_id
    frame_dir.mkdir(parents=True, exist_ok=False)
    capture = None
    try:
        capture = cv2.VideoCapture(str(path))
        if not capture.isOpened():
            raise VideoProcessingError("The uploaded file could not be opened as a supported video.")
        width = _positive_int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = _positive_int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = _positive_float(capture.get(cv2.CAP_PROP_FPS))
        total_frames = _positive_int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        sample_interval = VIDEO_SAMPLE_INTERVAL
        if total_frames is not None:
            sample_interval = max(sample_interval, math.ceil(total_frames / VIDEO_MAX_EXTRACTED_FRAMES))
        duration = total_frames / fps if total_frames is not None and fps else None
        fourcc = _positive_int(capture.get(cv2.CAP_PROP_FOURCC))
        codec = None
        if fourcc:
            raw_codec = "".join(chr((fourcc >> (8 * i)) & 0xFF) for i in range(4)).strip("\x00 ")
            codec = raw_codec or None

        extracted: list[ExtractedFrame] = []
        errors: list[str] = []
        frame_index = 0
        while len(extracted) < VIDEO_MAX_EXTRACTED_FRAMES:
            ok, frame = capture.read()
            if not ok:
                if frame_index == 0:
                    raise VideoProcessingError("The video contains no readable frames.")
                break
            if frame_index % sample_interval == 0:
                frame_file = frame_dir / f"frame-{frame_index:08d}.jpg"
                encoded_ok = cv2.imwrite(str(frame_file), frame, [cv2.IMWRITE_JPEG_QUALITY, 78])
                if not encoded_ok:
                    errors.append(f"Could not encode representative frame {frame_index}.")
                else:
                    image = base64.b64encode(frame_file.read_bytes()).decode("ascii")
                    extracted.append(ExtractedFrame(
                        frame_index=frame_index,
                        timestamp_seconds=round(frame_index / fps, 3) if fps else 0.0,
                        preview_data_url=f"data:image/jpeg;base64,{image}",
                    ))
            frame_index += 1

        if not extracted:
            raise VideoProcessingError("The video could not provide any representative frames.")
        return VideoProcessingResult(
            status="completed",
            processed_at=datetime.now(timezone.utc),
            metadata=VideoMetadata(
                original_filename=original_filename,
                width=width,
                height=height,
                fps=fps,
                total_frames=total_frames if total_frames is not None else frame_index,
                duration_seconds=round(duration, 3) if duration is not None else None,
                codec=codec,
            ),
            extracted_frame_count=len(extracted),
            frame_timestamps=[frame.timestamp_seconds for frame in extracted],
            processing_duration_seconds=round(time.perf_counter() - started, 4),
            errors=errors,
            frames=extracted,
        )
    finally:
        if capture is not None:
            capture.release()
        # Frame JPEGs are short lived. The response carries a small number of
        # previews; source videos are independently removed by the upload route.
        for child in frame_dir.iterdir():
            try:
                child.unlink(missing_ok=True)
            except OSError:
                logger.warning("Could not remove a temporary extracted frame", exc_info=True)
        try:
            frame_dir.rmdir()
        except OSError:
            logger.warning("Could not remove a temporary frame directory", exc_info=True)


def _positive_int(value: float) -> int | None:
    return int(value) if math.isfinite(value) and value > 0 else None


def _positive_float(value: float) -> float | None:
    return float(value) if math.isfinite(value) and value > 0 else None
