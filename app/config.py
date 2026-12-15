import logging
import os

logger = logging.getLogger(__name__)

LOCAL_FRONTEND = "http://localhost:3000"
SESSION_MAX_AGE_SECONDS = int(os.getenv("SESSION_MAX_AGE_SECONDS", str(7 * 24 * 3600)))


class ConfigError(RuntimeError):
    pass


def is_production():
    return os.getenv("ENVIRONMENT") == "production"


def validate_app_config():
    """Fail at startup, not on the first request, when required settings are missing."""
    required = ["SECRET_KEY", "DATABASE_URL", "OPENROUTER_API_KEY", "LLM_MODEL"]
    if is_production():
        required += ["FRONTEND_URL", "REDIRECT_URI"]

    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise ConfigError(f"Missing required environment variables: {', '.join(missing)}")

    if len(os.getenv("SECRET_KEY", "")) < 32:
        logger.warning("SECRET_KEY is shorter than 32 characters; use a long random value.")


def cors_origins():
    """Allowed browser origins: FRONTEND_URL, plus localhost outside production."""
    origins = []
    if not is_production():
        origins.append(LOCAL_FRONTEND)
    frontend = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    if frontend and frontend not in origins:
        origins.append(frontend)
    return origins
