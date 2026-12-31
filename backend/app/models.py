from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utc_now_naive() -> datetime:
    """SQLite stores UTC timestamps as naive datetimes; API responses add UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)

    users: Mapped[list["User"]] = relationship(back_populates="hospital")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="hospital")
    analyses: Mapped[list["AnalysisHistory"]] = relationship(back_populates="hospital")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="Admin", nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    hospital_id: Mapped[int | None] = mapped_column(ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)

    hospital: Mapped[Hospital | None] = relationship(back_populates="users")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    analyses: Mapped[list["AnalysisHistory"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    settings: Mapped[list["UserSetting"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_alert_confidence_range"),
        CheckConstraint("detection_status IN ('fall', 'normal')", name="ck_alert_detection_status"),
        Index("ix_alerts_user_created", "user_id", "created_at"),
        Index("ix_alerts_user_event_created", "user_id", "event_type", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    hospital_id: Mapped[int | None] = mapped_column(ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    detection_status: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False, index=True)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    alert_status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)

    user: Mapped[User] = relationship(back_populates="alerts")
    hospital: Mapped[Hospital | None] = relationship(back_populates="alerts")


class AnalysisHistory(Base):
    __tablename__ = "analysis_history"
    __table_args__ = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_analysis_confidence_range"),
        CheckConstraint("processing_status IN ('completed', 'failed')", name="ck_analysis_status"),
        Index("ix_analysis_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    hospital_id: Mapped[int | None] = mapped_column(ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(24), nullable=False)
    prediction_result: Mapped[str] = mapped_column(String(80), nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False)
    processing_status: Mapped[str] = mapped_column(String(24), default="completed", nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    processing_details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False, index=True)

    user: Mapped[User] = relationship(back_populates="analyses")
    hospital: Mapped[Hospital | None] = relationship(back_populates="analyses")


class UserSetting(Base):
    __tablename__ = "user_settings"
    __table_args__ = (
        UniqueConstraint("user_id", "category", name="uq_user_setting_category"),
        CheckConstraint(
            "category IN ('general', 'camera', 'detection', 'alerts', 'history', 'profile', 'hospital')",
            name="ck_user_setting_category",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    values_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, onupdate=utc_now_naive, nullable=False)

    user: Mapped[User] = relationship(back_populates="settings")
