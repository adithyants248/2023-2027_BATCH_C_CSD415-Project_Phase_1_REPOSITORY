from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import BOOTSTRAP_HOSPITAL, BOOTSTRAP_NAME, BOOTSTRAP_PASSWORD, BOOTSTRAP_USERNAME
from app.models import User
from app.repositories import ensure_user_settings, get_or_create_hospital, get_user_by_username
from app.core.security import hash_password


def initialize_application_data(db: Session) -> None:
    try:
        hospital = get_or_create_hospital(db, BOOTSTRAP_HOSPITAL)
        if BOOTSTRAP_USERNAME and BOOTSTRAP_PASSWORD:
            user = get_user_by_username(db, BOOTSTRAP_USERNAME)
            if user is None:
                user = User(
                    username=BOOTSTRAP_USERNAME,
                    password_hash=hash_password(BOOTSTRAP_PASSWORD),
                    display_name=BOOTSTRAP_NAME,
                    role="Admin",
                    hospital_id=hospital.id,
                )
                db.add(user)
                db.flush()
            ensure_user_settings(db, user.id)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
