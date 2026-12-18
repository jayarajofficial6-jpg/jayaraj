"""Parking booking routes."""

from flask import Blueprint, g, request

from app.services import booking_service
from app.utils.decorators import admin_required, auth_required
from app.utils.errors import ValidationError
from app.utils.responses import success_response
from app.utils.validators import optional_str, parse_datetime, require_json_dict

bookings_bp = Blueprint("bookings", __name__, url_prefix="/api/bookings")


@bookings_bp.post("/check-availability")
@auth_required
def check_availability():
    """Check whether a slot is available for a requested date/time window."""
    data = require_json_dict(request.get_json(silent=True))
    if data.get("slot_id") is None or not data.get("start_time") or not data.get("end_time"):
        raise ValidationError("Fields 'slot_id', 'start_time', and 'end_time' are required.")

    try:
        slot_id = int(data["slot_id"])
    except (TypeError, ValueError):
        raise ValidationError("Field 'slot_id' must be an integer.")

    vehicle_id = None
    if data.get("vehicle_id") is not None:
        try:
            vehicle_id = int(data["vehicle_id"])
        except (TypeError, ValueError):
            raise ValidationError("Field 'vehicle_id' must be an integer.")

    start_time = parse_datetime(data.get("start_time"), field="start_time")
    end_time = parse_datetime(data.get("end_time"), field="end_time")

    result = booking_service.check_slot_availability(
        slot_id=slot_id,
        start_time=start_time,
        end_time=end_time,
        vehicle_id=vehicle_id,
    )
    return success_response(data=result, message="Slot availability checked.")


@bookings_bp.post("")
@auth_required
def create_booking():
    """Book a parking slot."""
    data = require_json_dict(request.get_json(silent=True))
    booking = booking_service.create_booking(g.current_user, data)
    return success_response(
        data=booking.to_dict(),
        message="Parking booking created successfully.",
        status_code=201,
    )


@bookings_bp.get("")
@auth_required
def list_bookings():
    """List bookings for the current user (or all bookings for admin)."""
    slot_id = None
    if request.args.get("slot_id") is not None:
        try:
            slot_id = int(request.args["slot_id"])
        except ValueError:
            raise ValidationError("Query parameter 'slot_id' must be an integer.")

    user_id_filter = None
    if request.args.get("user_id") is not None:
        try:
            user_id_filter = int(request.args["user_id"])
        except ValueError:
            raise ValidationError("Query parameter 'user_id' must be an integer.")

    bookings = booking_service.list_bookings(
        user=g.current_user,
        status=request.args.get("status"),
        slot_id=slot_id,
        user_id_filter=user_id_filter,
    )
    return success_response(
        data=[b.to_dict() for b in bookings],
        message="Bookings fetched successfully.",
        meta={"count": len(bookings)},
    )


@bookings_bp.get("/<booking_ref>")
@auth_required
def get_booking(booking_ref: str):
    """Fetch a single booking by numeric ID or booking_code."""
    booking = booking_service.get_booking(g.current_user, booking_ref)
    return success_response(data=booking.to_dict(), message="Booking fetched successfully.")


@bookings_bp.route("/<int:booking_id>/approve", methods=["PATCH", "POST"])
@admin_required
def approve_booking(booking_id: int):
    """Approve a pending booking (Admin only)."""
    payload = request.get_json(silent=True) or {}
    remarks = optional_str(payload, "admin_remarks", max_length=255) if isinstance(payload, dict) else None
    booking = booking_service.approve_booking(g.current_user, booking_id, remarks=remarks)
    return success_response(data=booking.to_dict(), message="Booking approved successfully.")


@bookings_bp.route("/<int:booking_id>/reject", methods=["PATCH", "POST"])
@admin_required
def reject_booking(booking_id: int):
    """Reject a pending booking (Admin only)."""
    payload = request.get_json(silent=True) or {}
    remarks = optional_str(payload, "admin_remarks", max_length=255) if isinstance(payload, dict) else None
    booking = booking_service.reject_booking(g.current_user, booking_id, remarks=remarks)
    return success_response(data=booking.to_dict(), message="Booking rejected successfully.")


@bookings_bp.route("/<int:booking_id>/cancel", methods=["PATCH", "POST"])
@auth_required
def cancel_booking(booking_id: int):
    """Cancel a booking (Owner or Admin)."""
    payload = request.get_json(silent=True) or {}
    remarks = optional_str(payload, "reason", max_length=255) if isinstance(payload, dict) else None
    booking = booking_service.cancel_booking(g.current_user, booking_id, remarks=remarks)
    return success_response(data=booking.to_dict(), message="Booking cancelled successfully.")


@bookings_bp.route("/<int:booking_id>/complete", methods=["PATCH", "POST"])
@auth_required
def complete_booking(booking_id: int):
    """Mark an approved booking as completed and release the slot."""
    booking = booking_service.complete_booking(g.current_user, booking_id)
    return success_response(data=booking.to_dict(), message="Booking completed successfully.")
