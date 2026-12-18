"""Authentication and profile routes."""

from flask import Blueprint, g, request
from flask_jwt_extended import get_jwt

from app.services import auth_service
from app.utils.decorators import auth_required
from app.utils.responses import success_response
from app.utils.validators import require_json_dict

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    """Register a new user account."""
    data = require_json_dict(request.get_json(silent=True))
    result = auth_service.register_user(data)
    return success_response(
        data=result,
        message="User registered successfully.",
        status_code=201,
    )


@auth_bp.post("/login")
def login():
    """Authenticate user or admin and return JWT."""
    data = require_json_dict(request.get_json(silent=True))
    result = auth_service.login_user(data, admin_only=False)
    return success_response(data=result, message="Login successful.")


@auth_bp.post("/admin/login")
def admin_login():
    """Authenticate administrator and return JWT."""
    data = require_json_dict(request.get_json(silent=True))
    result = auth_service.login_user(data, admin_only=True)
    return success_response(data=result, message="Admin login successful.")


@auth_bp.post("/logout")
@auth_required
def logout():
    """Revoke current JWT access token."""
    auth_service.logout_token(get_jwt(), g.current_user.id)
    return success_response(message="Logged out successfully.")


@auth_bp.get("/me")
@auth_required
def get_me():
    """Get authenticated user's profile."""
    return success_response(data=g.current_user.to_dict(), message="Profile fetched.")


@auth_bp.put("/me")
@auth_required
def update_me():
    """Update authenticated user's profile."""
    data = require_json_dict(request.get_json(silent=True))
    user = auth_service.update_profile(g.current_user, data)
    return success_response(data=user.to_dict(), message="Profile updated successfully.")


@auth_bp.put("/change-password")
@auth_required
def change_password():
    """Change authenticated user's password."""
    data = require_json_dict(request.get_json(silent=True))
    auth_service.change_password(g.current_user, data)
    return success_response(message="Password updated successfully.")


@auth_bp.post("/forgot-password")
def forgot_password():
    """Initiate password recovery request."""
    data = require_json_dict(request.get_json(silent=True))
    msg = auth_service.request_password_recovery(data.get("email", ""))
    return success_response(data={"message": msg}, message=msg)
