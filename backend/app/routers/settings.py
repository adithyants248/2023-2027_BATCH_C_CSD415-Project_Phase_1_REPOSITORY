from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import User
from app.repositories import ensure_user_settings, flatten_settings, persist_settings
from app.routers.auth import current_user
from app.schemas import DetectionSettings

router = APIRouter()


@router.get("", response_model=DetectionSettings)
def get_settings(user: User = Depends(current_user), db: Session = Depends(get_db)) -> DetectionSettings:
    rows = ensure_user_settings(db, user.id)
    db.commit()
    return DetectionSettings.model_validate(flatten_settings(rows))


@router.put("", response_model=DetectionSettings)
def update_settings(
    payload: DetectionSettings,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> DetectionSettings:
    settings = persist_settings(db, user.id, payload.model_dump())
    return DetectionSettings.model_validate(settings)
