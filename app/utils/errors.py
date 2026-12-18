"""Custom application exceptions and global Flask error handlers."""

from flask import Flask
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.utils.responses import error_response


class AppError(Exception):
    """Base domain exception mapped to a consistent HTTP JSON error."""

    status_code = 400
    error_code = "BAD_REQUEST"

    def __init__(self, message: str, status_code: int | None = None, error_code: str | None = None, details=None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details


class ValidationError(AppError):
    status_code = 400
    error_code = "VALIDATION_ERROR"


class UnauthorizedError(AppError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ForbiddenError(AppError):
    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(AppError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    error_code = "CONFLICT"


def register_error_handlers(app: Flask) -> None:
    """Attach JSON error handlers for domain, HTTP, and database errors."""

    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        return error_response(
            message=exc.message,
            status_code=exc.status_code,
            error_code=exc.error_code,
            details=exc.details,
        )

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(exc: IntegrityError):
        return error_response(
            message="Database constraint violation (duplicate or invalid reference).",
            status_code=409,
            error_code="DATABASE_CONFLICT",
        )

    @app.errorhandler(SQLAlchemyError)
    def handle_sqlalchemy_error(exc: SQLAlchemyError):
        return error_response(
            message="A database error occurred while processing the request.",
            status_code=500,
            error_code="DATABASE_ERROR",
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        return error_response(
            message=exc.description or exc.name,
            status_code=exc.code or 500,
            error_code=exc.name.upper().replace(" ", "_"),
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        app.logger.exception("Unhandled exception: %s", exc)
        return error_response(
            message="An unexpected internal server error occurred.",
            status_code=500,
            error_code="INTERNAL_SERVER_ERROR",
        )
