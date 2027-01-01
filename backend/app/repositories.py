from datetime import datetime, timezone

from sqlalchemy import Select, case, exists, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Alert, AnalysisHistory, Hospital, User, UserSetting

SETTING_DEFAULTS = {
    "general": {},
    "camera": {"preferred_device": "default"},
    "detection": {"threshold": 0.7, "verification_seconds": 2.5},
    "alerts": {"alerts_enabled": True},
    "history": {"save_history": True},
    "profile": {},
    "hospital": {},
}


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_or_create_hospital(db: Session, name: str) -> Hospital:
    hospital = db.scalar(select(Hospital).where(Hospital.name == name))
    if hospital is not None:
        return hospital
    hospital = Hospital(name=name)
    db.add(hospital)
    db.flush()
    return hospital


def ensure_user_settings(db: Session, user_id: int) -> list[UserSetting]:
    rows = list(db.scalars(select(UserSetting).where(UserSetting.user_id == user_id)))
    present = {row.category for row in rows}
    for category, defaults in SETTING_DEFAULTS.items():
        if category not in present:
            row = UserSetting(user_id=user_id, category=category, values_json=dict(defaults))
            db.add(row)
            rows.append(row)
    db.flush()
    return rows


def flatten_settings(rows: list[UserSetting]) -> dict:
    values = {category: dict(defaults) for category, defaults in SETTING_DEFAULTS.items()}
    for row in rows:
        values[row.category].update(row.values_json or {})
    return {
        **values["detection"],
        **values["alerts"],
        **values["history"],
    }


def persist_settings(db: Session, user_id: int, updates: dict) -> dict:
    rows = ensure_user_settings(db, user_id)
    by_category = {row.category: row for row in rows}
    by_category["detection"].values_json = {
        "threshold": updates["threshold"],
        "verification_seconds": updates["verification_seconds"],
    }
    by_category["alerts"].values_json = {"alerts_enabled": updates["alerts_enabled"]}
    by_category["history"].values_json = {"save_history": updates["save_history"]}
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return flatten_settings(rows)


def list_alert_records(
    db: Session,
    user_id: int,
    event_type: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
    confirmed_only: bool = False,
) -> list[Alert]:
    query: Select = select(Alert).where(Alert.user_id == user_id)
    if confirmed_only:
        confirmed_analysis = exists(
            select(AnalysisHistory.id).where(
                AnalysisHistory.user_id == Alert.user_id,
                AnalysisHistory.source_filename == Alert.source_reference,
                AnalysisHistory.analysis_type.in_(("upload", "live")),
                AnalysisHistory.prediction_result == "Fall",
                AnalysisHistory.processing_status == "completed",
                AnalysisHistory.model_name.like("GuardianEye%"),
            )
        )
        query = query.where(
            Alert.event_type == "Fall Detected",
            Alert.detection_status == "fall",
            confirmed_analysis,
        )
    if event_type:
        query = query.where(Alert.event_type == event_type)
    if start:
        query = query.where(Alert.created_at >= as_utc_naive(start))
    if end:
        query = query.where(Alert.created_at < as_utc_naive(end))
    query = query.order_by(Alert.created_at.desc(), Alert.id.desc()).limit(limit)
    return list(db.scalars(query))


def list_analysis_records(db: Session, user_id: int, limit: int = 50, offset: int = 0) -> list[AnalysisHistory]:
    query = (
        select(AnalysisHistory)
        .where(AnalysisHistory.user_id == user_id)
        .order_by(AnalysisHistory.created_at.desc(), AnalysisHistory.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(query))


def summarize_analyses(db: Session, user_id: int, start: datetime, end: datetime) -> dict[str, int]:
    start_utc = as_utc_naive(start)
    end_utc = as_utc_naive(end)
    in_window = (AnalysisHistory.created_at >= start_utc, AnalysisHistory.created_at < end_utc)
    completed = AnalysisHistory.processing_status == "completed"
    row = db.execute(select(
        func.count(AnalysisHistory.id).filter(completed),
        func.coalesce(func.sum(case((completed & (AnalysisHistory.prediction_result == "Fall"), 1), else_=0)), 0),
        func.coalesce(func.sum(case((completed & (AnalysisHistory.prediction_result == "Normal"), 1), else_=0)), 0),
        func.coalesce(func.sum(case((completed & in_window[0] & in_window[1], 1), else_=0)), 0),
        func.coalesce(func.sum(case((completed & (AnalysisHistory.prediction_result == "Fall") & in_window[0] & in_window[1], 1), else_=0)), 0),
        func.coalesce(func.sum(case((completed & (AnalysisHistory.prediction_result == "Normal") & in_window[0] & in_window[1], 1), else_=0)), 0),
    ).where(AnalysisHistory.user_id == user_id)).one()
    return {
        "total_events": int(row[0] or 0),
        "fall_alerts": int(row[1] or 0),
        "normal_activity": int(row[2] or 0),
        "today_events": int(row[3] or 0),
        "today_falls": int(row[4] or 0),
        "today_normal": int(row[5] or 0),
    }


def save_analysis_and_alert(
    db: Session,
    user: User,
    source_filename: str,
    analysis_type: str,
    label: str,
    confidence: float,
    model_name: str,
    save_alert_history: bool,
    processing_details: dict | None = None,
) -> AnalysisHistory:
    status = "fall" if label == "Fall" else "normal"
    history = AnalysisHistory(
        user_id=user.id,
        hospital_id=user.hospital_id,
        source_filename=source_filename,
        analysis_type=analysis_type,
        prediction_result=label,
        confidence=confidence,
        processing_status="completed",
        model_name=model_name,
        processing_details=processing_details,
    )
    db.add(history)
    if save_alert_history:
        db.add(Alert(
            user_id=user.id,
            hospital_id=user.hospital_id,
            event_type="Fall Detected" if status == "fall" else "Normal Activity",
            detection_status=status,
            confidence=confidence,
            source_reference=source_filename,
            alert_status="open" if status == "fall" else "informational",
        ))
    try:
        db.commit()
        db.refresh(history)
    except SQLAlchemyError:
        db.rollback()
        raise
    return history


def as_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
