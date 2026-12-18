"""Health check and root metadata endpoints."""

from flask import Blueprint
from sqlalchemy import text

from app.extensions import db
from app.utils.responses import error_response, success_response

health_bp = Blueprint("health", __name__)


@health_bp.get("/")
def index():
    """API root metadata endpoint."""
    return success_response(
        data={
            "service": "Vehicle Parking Management System API",
            "version": "1.0.0",
            "health_endpoint": "/api/health",
        },
        message="Vehicle Parking Management System backend is running.",
    )


@health_bp.get("/api/health")
def health_check():
    """Verify API and MySQL database connectivity."""
    try:
        db.session.execute(text("SELECT 1"))
    except Exception as exc:
        return error_response(
            message=f"Database connectivity check failed: {exc}",
            status_code=503,
            error_code="DATABASE_UNAVAILABLE",
        )

    return success_response(
        data={"status": "healthy", "database": "connected"},
        message="Service and database are healthy.",
    )
