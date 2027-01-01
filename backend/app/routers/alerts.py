from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import User
from app.repositories import as_utc, list_alert_records
from app.routers.auth import current_user
from app.schemas import AlertResponse

router = APIRouter()
EventFilter = Literal["Fall Detected", "Normal Activity"]


@router.get("", response_model=list[AlertResponse])
def list_alerts(
    event_type: EventFilter | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=100),
    confirmed_only: bool = False,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> list[AlertResponse]:
    records = list_alert_records(
        db,
        user.id,
        event_type=event_type,
        start=start,
        end=end,
        limit=limit,
        confirmed_only=confirmed_only,
    )
    return [
        AlertResponse(
            id=record.id,
            type=record.event_type,
            confidence=record.confidence,
            created_at=as_utc(record.created_at),
            source=record.source_reference,
            alert_status=record.alert_status,
        )
        for record in records
    ]
