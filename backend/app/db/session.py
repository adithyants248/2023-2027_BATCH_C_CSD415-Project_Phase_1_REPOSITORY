from collections.abc import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
)


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    # Import registers all ORM models with the shared metadata before create_all.
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    ensure_analysis_processing_details(engine)


def ensure_analysis_processing_details(target_engine) -> None:
    # create_all does not add columns to existing SQLite tables. This nullable
    # addition keeps Phase 2 databases readable without rebuilding any table.
    columns = {column["name"] for column in inspect(target_engine).get_columns("analysis_history")}
    if "processing_details" not in columns:
        with target_engine.begin() as connection:
            connection.execute(text("ALTER TABLE analysis_history ADD COLUMN processing_details JSON NULL"))
