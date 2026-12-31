import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import APP_ENV
from app.db.session import SessionLocal, create_tables
from app.routers import alerts, analysis, auth, monitoring, settings
from app.services.bootstrap import initialize_application_data
from app.services.live_monitoring import live_monitoring_service

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_tables()
    with SessionLocal() as db:
        initialize_application_data(db)
    live_monitoring_service.start()
    try:
        yield
    finally:
        live_monitoring_service.close()


app = FastAPI(
    title="Sookshma Dharshini AI API",
    version="0.2.0",
    description="Local API for elderly fall-monitoring application",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router, prefix="/api/auth", tags=["authentication"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
app.include_router(monitoring.router, prefix="/api/monitoring", tags=["live monitoring"])
app.include_router(alerts.router, prefix="/api/alerts", tags=["alerts"])
app.include_router(settings.router, prefix="/api/settings", tags=["settings"])


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(_request: Request, error: SQLAlchemyError):
    logger.error("Database operation failed", exc_info=(type(error), error, error.__traceback__))
    return JSONResponse(status_code=503, content={"detail": "The database is temporarily unavailable."})


@app.get("/api/health")
def health():
    return {"status": "ok", "environment": APP_ENV}
