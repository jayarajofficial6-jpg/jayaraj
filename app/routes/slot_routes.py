"""Parking slot management routes."""

from flask import Blueprint, g, request

from app.services import slot_service
from app.utils.decorators import admin_required, staff_required
from app.utils.errors import ValidationError
from app.utils.responses import success_response
from app.utils.validators import parse_datetime, require_json_dict

slots_bp = Blueprint("slots", __name__, url_prefix="/api/slots")


@slots_bp.post("")
@admin_required
def create_slot():
    """Add a new parking slot (Admin only)."""
    data = require_json_dict(request.get_json(silent=True))
    slot = slot_service.create_slot(data, actor=g.current_user)
    return success_response(
        data=slot.to_dict(),
        message="Parking slot created successfully.",
        status_code=201,
    )


@slots_bp.get("")
def list_slots():
    """List parking slots with optional filters for status, vehicle_type, floor, zone, and time window."""
    raw_active = request.args.get("is_active")
    is_active = None
    if raw_active is not None:
        val = raw_active.strip().lower()
        if val in ("true", "1"):
            is_active = True
        elif val in ("false", "0"):
            is_active = False
        else:
            raise ValidationError("Query parameter 'is_active' must be true or false.")

    raw_start = request.args.get("start_time")
    raw_end = request.args.get("end_time")
    start_time = parse_datetime(raw_start, "start_time") if raw_start else None
    end_time = parse_datetime(raw_end, "end_time") if raw_end else None
    if (start_time is None) != (end_time is None):
        raise ValidationError("Provide both 'start_time' and 'end_time' to check window availability.")

    slots = slot_service.list_slots(
        status=request.args.get("status"),
        vehicle_type=request.args.get("vehicle_type"),
        floor=request.args.get("floor"),
        zone=request.args.get("zone"),
        is_active=is_active,
        start_time=start_time,
        end_time=end_time,
    )
    return success_response(
        data=slots,
        message="Parking slots fetched successfully.",
        meta={"count": len(slots)},
    )


@slots_bp.get("/availability")
def slot_availability():
    """Display available, occupied, and maintenance slot counts categorized by vehicle type."""
    summary = slot_service.get_slot_availability_summary()
    return success_response(
        data=summary,
        message="Parking slot availability summary fetched.",
    )


@slots_bp.get("/<int:slot_id>")
def get_slot(slot_id: int):
    """Get parking slot details by ID."""
    slot = slot_service.get_slot(slot_id)
    return success_response(data=slot.to_dict(), message="Parking slot fetched successfully.")


@slots_bp.put("/<int:slot_id>")
@admin_required
def update_slot(slot_id: int):
    """Update parking slot details (Admin only)."""
    data = require_json_dict(request.get_json(silent=True))
    slot = slot_service.update_slot(slot_id, data, actor=g.current_user)
    return success_response(data=slot.to_dict(), message="Parking slot updated successfully.")


@slots_bp.patch("/<int:slot_id>/status")
@staff_required
def update_slot_status(slot_id: int):
    """Update parking slot status / maintenance note (Attendant or Admin)."""
    data = require_json_dict(request.get_json(silent=True))
    payload = {"status": data.get("status")}
    if "maintenance_note" in data:
        payload["maintenance_note"] = data["maintenance_note"]
    slot = slot_service.update_slot(slot_id, payload, actor=g.current_user)
    return success_response(data=slot.to_dict(), message="Parking slot status updated successfully.")


@slots_bp.delete("/<int:slot_id>")
@admin_required
def delete_slot(slot_id: int):
    """Delete a parking slot (Admin only)."""
    slot_service.delete_slot(slot_id)
    return success_response(message="Parking slot deleted successfully.")
