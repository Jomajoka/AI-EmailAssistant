from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware
from fastapi.middleware.cors import CORSMiddleware
from app.database.db import init_db
from app.routers.process import router as process_router
from app.routers.data import router as data_router
from app.auth.google import ReauthRequired
from app.auth.routes import router as auth_router
from app.routers.sync import router as sync_router
from app.routers.account import router as account_router
from app.routers.jobs import router as jobs_router
from app.routers.corrections import router as corrections_router
from app.services.job_service import fail_stale_jobs
from app.security.encryption import validate_encryption_config
from app.config import (
    SESSION_MAX_AGE_SECONDS,
    cors_origins,
    is_production,
    validate_app_config,
)
import logging
import os

def create_app():
    # Uvicorn configures its own loggers only; give app.* loggers INFO output too.
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(levelname)s %(name)s: %(message)s")
    validate_app_config()
    validate_encryption_config()
    init_db()
    # Jobs run in-process, so any left active by a previous instance are dead.
    fail_stale_jobs()

    app = FastAPI()

    production = is_production()

    app.add_middleware(
        SessionMiddleware,
        secret_key=os.getenv("SECRET_KEY"),
        same_site="none" if production else "lax",
        https_only=production,
        # The cookie is re-sent on every response, so this is an idle timeout.
        max_age=SESSION_MAX_AGE_SECONDS
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ReauthRequired)
    def reauth_required(request: Request, exc: ReauthRequired):
        return JSONResponse(status_code=401, content={"detail": "reauth_required"})

    @app.get("/")
    def root():
        return {"message": "EmailAssist API"}

    app.include_router(auth_router)
    app.include_router(sync_router)
    app.include_router(process_router)
    app.include_router(data_router)
    app.include_router(account_router)
    app.include_router(jobs_router)
    app.include_router(corrections_router)

    return app  
