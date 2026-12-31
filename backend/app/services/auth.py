from sqlalchemy.orm import Session

from app.models import User
from app.repositories import get_user_by_username
from app.core.security import verify_password


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    user = get_user_by_username(db, username)
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user
