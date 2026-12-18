"""Application configuration loaded from environment variables."""

from datetime import timedelta
import os
from urllib.parse import quote_plus


def _build_mysql_uri() -> str:
    """Build a PyMySQL connection URI from individual DB_* env vars."""
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        return explicit_url

    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "3306")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "vehicle_parking_db")

    encoded_user = quote_plus(user)
    encoded_password = quote_plus(password)
    auth = f"{encoded_user}:{encoded_password}" if password else encoded_user
    return f"mysql+pymysql://{auth}@{host}:{port}/{db_name}?charset=utf8mb4"


def _parse_cors_origins() -> list[str] | str:
    raw = os.getenv("CORS_ORIGINS", "*").strip()
    if raw == "*" or not raw:
        return "*"
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins if len(origins) > 1 else origins[0]


class BaseConfig:
    """Shared defaults for all environments."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-secret-key-change-me-32bytes")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-only-insecure-jwt-secret-key-change-me-32bytes")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_HOURS", "24"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }
    CORS_ORIGINS = _parse_cors_origins()
    JSON_SORT_KEYS = False


class DevelopmentConfig(BaseConfig):
    """Local development configuration targeting XAMPP MySQL."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()


class TestingConfig(BaseConfig):
    """Isolated test configuration (supports TEST_DATABASE_URL or SQLite)."""

    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = {}


class ProductionConfig(BaseConfig):
    """Production configuration requiring explicit environment secrets."""

    DEBUG = False
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
