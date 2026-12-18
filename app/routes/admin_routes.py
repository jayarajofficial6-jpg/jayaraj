"""Admin dashboard and user management routes."""

from flask import Blueprint, g, request

from app.services import audit_service, dashboard_service
from app.utils.decorators import admin_required
from app.utils.responses import success_response
from app.utils.validators import require_json_dict

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/dashboard")
@admin_required
def get_dashboard():
    """Return aggregate user, vehicle, slot, booking, and revenue metrics."""
    summary = dashboard_service.get_admin_dashboard_summary()
    return success_response(
        data=summary,
        message="Admin dashboard summary fetched successfully.",
    )


@admin_bp.get("/users")
@admin_required
def list_users():
    """List registered users (Admin only)."""
    users = dashboard_service.list_all_users(role=request.args.get("role"))
    return success_response(
        data=[u.to_dict() for u in users],
        message="Users fetched successfully.",
        meta={"count": len(users)},
    )


@admin_bp.patch("/users/<int:user_id>/status")
@admin_required
def toggle_user_status(user_id: int):
    """Activate or deactivate a user account (Admin only)."""
    data = require_json_dict(request.get_json(silent=True))
    user = dashboard_service.set_user_active_status(user_id, data.get("is_active"), actor=g.current_user)
    return success_response(
        data=user.to_dict(),
        message="User account status updated successfully.",
    )


@admin_bp.patch("/users/<int:user_id>/role")
@admin_required
def update_user_role(user_id: int):
    """Update a user's role (Admin only)."""
    data = require_json_dict(request.get_json(silent=True))
    user = dashboard_service.set_user_role(user_id, data.get("role"), actor=g.current_user)
    return success_response(
        data=user.to_dict(),
        message="User role updated successfully.",
    )


@admin_bp.get("/audit-logs")
@admin_required
def list_audit_logs():
    """List system audit log entries (Admin only)."""
    logs = audit_service.list_audit_logs()
    return success_response(
        data=[entry.to_dict() for entry in logs],
        message="Audit logs fetched successfully.",
        meta={"count": len(logs)},
    )
