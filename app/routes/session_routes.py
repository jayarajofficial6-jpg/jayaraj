"""Gate entry/exit parking session routes."""

from flask import Blueprint, g, request

from app.services import session_service
from app.utils.decorators import auth_required, staff_required
from app.utils.errors import ValidationError
from app.utils.responses import success_response
from app.utils.validators import require_json_dict

sessions_bp = Blueprint("sessions", __name__, url_prefix="/api/sessions")


@sessions_bp.get("")
@auth_required
def list_sessions():
    """List parking sessions (drivers see their own vehicles; attendants/admins see all)."""
    user_id_filter = None
    if request.args.get("user_id") is not None:
        try:
            user_id_filter = int(request.args["user_id"])
        except ValueError:
            raise ValidationError("Query parameter 'user_id' must be an integer.")

    sessions = session_service.list_sessions(
        user=g.current_user,
        status=request.args.get("status"),
        user_id_filter=user_id_filter,
    )
    return success_response(
        data=[s.to_dict() for s in sessions],
        message="Parking sessions fetched successfully.",
        meta={"count": len(sessions)},
    )


@sessions_bp.post("/entry")
@staff_required
def record_entry():
    """Record a vehicle gate entry (Attendant or Admin)."""
    data = require_json_dict(request.get_json(silent=True))
    session = session_service.record_entry(g.current_user, data)
    return success_response(
        data=session.to_dict(),
        message="Vehicle entry recorded successfully.",
        status_code=201,
    )


@sessions_bp.post("/<session_ref>/exit-preview")
@staff_required
def preview_exit(session_ref: str):
    """Preview exit fee calculation for an active session (Attendant or Admin)."""
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        data = {}
    preview = session_service.compute_exit_preview(session_ref, data)
    return success_response(data=preview, message="Exit fee preview calculated.")


@sessions_bp.post("/<session_ref>/exit")
@staff_required
def record_exit(session_ref: str):
    """Close an active parking session and record payment/receipt (Attendant or Admin)."""
    data = require_json_dict(request.get_json(silent=True))
    result = session_service.record_exit(g.current_user, session_ref, data)
    return success_response(data=result, message="Vehicle exit processed successfully.")
