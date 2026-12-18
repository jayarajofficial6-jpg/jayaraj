"""Standardized JSON API response builders."""

from flask import jsonify


def success_response(data=None, message: str = "Success", status_code: int = 200, meta: dict | None = None):
    """Build a uniform success JSON response."""
    payload = {
        "success": True,
        "message": message,
        "data": data,
    }
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code


def error_response(
    message: str = "Request failed",
    status_code: int = 400,
    error_code: str = "ERROR",
    details=None,
):
    """Build a uniform error JSON response."""
    payload = {
        "success": False,
        "message": message,
        "error": error_code,
    }
    if details is not None:
        payload["details"] = details
    return jsonify(payload), status_code
