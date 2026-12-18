"""Parking booking and availability service."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import math
import uuid

from app.extensions import db
from app.models.booking import Booking
from app.models.slot import ParkingSlot
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.audit_service import record_audit_event
from app.utils.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.utils.validators import optional_str, parse_datetime


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _generate_booking_code() -> str:
    stamp = _utcnow().strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"PKG-{stamp}-{suffix}"


def calculate_parking_fee(hourly_rate: Decimal | float, start_time: datetime, end_time: datetime) -> dict:
    """Calculate billed hours (minimum 1 hour, rounded up) and fee amount."""
    if end_time <= start_time:
        raise ValidationError("end_time must be strictly greater than start_time.")

    total_seconds = (end_time - start_time).total_seconds()
    duration_minutes = int(math.ceil(total_seconds / 60))
    billed_hours = max(1, int(math.ceil(total_seconds / 3600)))
    rate = Decimal(str(hourly_rate)).quantize(Decimal("0.01"))
    amount = (rate * Decimal(billed_hours)).quantize(Decimal("0.01"))

    return {
        "duration_minutes": duration_minutes,
        "billed_hours": billed_hours,
        "hourly_rate": float(rate),
        "estimated_amount": float(amount),
        "estimated_amount_decimal": amount,
    }


def check_slot_availability(
    slot_id: int,
    start_time: datetime,
    end_time: datetime,
    vehicle_id: int | None = None,
    exclude_booking_id: int | None = None,
) -> dict:
    """Verify whether a parking slot (and optional vehicle) is free for [start_time, end_time)."""
    if end_time <= start_time:
        raise ValidationError("end_time must be strictly greater than start_time.")

    slot = db.session.get(ParkingSlot, slot_id)
    if not slot:
        raise NotFoundError("Parking slot not found.")

    reasons: list[str] = []
    if not slot.is_active:
        reasons.append("Parking slot is inactive.")
    if slot.status == "maintenance":
        reasons.append("Parking slot is currently under maintenance.")

    overlap_query = Booking.query.filter(
        Booking.slot_id == slot.id,
        Booking.status.in_(["pending", "approved"]),
        Booking.start_time < end_time,
        Booking.end_time > start_time,
    )
    if exclude_booking_id is not None:
        overlap_query = overlap_query.filter(Booking.id != exclude_booking_id)

    conflicting_slot_booking = overlap_query.first()
    if conflicting_slot_booking:
        reasons.append(
            f"Slot already has an overlapping {conflicting_slot_booking.status} booking ({conflicting_slot_booking.booking_code})."
        )
    elif slot.status == "occupied":
        now = _utcnow()
        # If an admin manually marked the slot occupied without an active booking covering now,
        # block immediate overlapping bookings.
        if start_time <= now + timedelta(minutes=5) and end_time > now:
            reasons.append("Parking slot is currently marked as occupied.")

    if vehicle_id is not None:
        vehicle_overlap_query = Booking.query.filter(
            Booking.vehicle_id == vehicle_id,
            Booking.status.in_(["pending", "approved"]),
            Booking.start_time < end_time,
            Booking.end_time > start_time,
        )
        if exclude_booking_id is not None:
            vehicle_overlap_query = vehicle_overlap_query.filter(Booking.id != exclude_booking_id)
        conflicting_vehicle_booking = vehicle_overlap_query.first()
        if conflicting_vehicle_booking:
            reasons.append(
                f"Vehicle already has an overlapping booking ({conflicting_vehicle_booking.booking_code})."
            )

    fee_info = calculate_parking_fee(slot.hourly_rate, start_time, end_time)
    return {
        "available": len(reasons) == 0,
        "reasons": reasons,
        "slot": slot.to_dict(),
        "duration_minutes": fee_info["duration_minutes"],
        "billed_hours": fee_info["billed_hours"],
        "estimated_amount": fee_info["estimated_amount"],
    }


def _sync_slot_occupancy_on_release(slot: ParkingSlot) -> None:
    """Set slot status to available if no other approved booking covers right now."""
    if slot.status != "occupied":
        return
    now = _utcnow()
    still_occupied = Booking.query.filter(
        Booking.slot_id == slot.id,
        Booking.status == "approved",
        Booking.start_time <= now,
        Booking.end_time > now,
    ).first()
    if not still_occupied:
        slot.status = "available"


def create_booking(user: User, data: dict) -> Booking:
    """Create a new parking booking while preventing double booking."""
    for field in ("vehicle_id", "slot_id", "start_time", "end_time"):
        if data.get(field) is None:
            raise ValidationError(f"Field '{field}' is required.")

    try:
        vehicle_id = int(data["vehicle_id"])
        slot_id = int(data["slot_id"])
    except (TypeError, ValueError):
        raise ValidationError("Fields 'vehicle_id' and 'slot_id' must be integers.")

    start_time = parse_datetime(data.get("start_time"), field="start_time")
    end_time = parse_datetime(data.get("end_time"), field="end_time")
    notes = optional_str(data, "notes", max_length=255)

    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        raise NotFoundError("Vehicle not found.")
    if user.role != "admin" and vehicle.user_id != user.id:
        raise ForbiddenError("You can only book slots using your own registered vehicles.")

    slot = db.session.get(ParkingSlot, slot_id)
    if not slot:
        raise NotFoundError("Parking slot not found.")

    if vehicle.vehicle_type != slot.vehicle_type:
        raise ValidationError(
            f"Vehicle type '{vehicle.vehicle_type}' does not match slot '{slot.slot_code}' type '{slot.vehicle_type}'."
        )

    availability = check_slot_availability(
        slot_id=slot.id,
        start_time=start_time,
        end_time=end_time,
        vehicle_id=vehicle.id,
    )
    if not availability["available"]:
        raise ConflictError(" ".join(availability["reasons"]))

    fee_info = calculate_parking_fee(slot.hourly_rate, start_time, end_time)

    booking = Booking(
        booking_code=_generate_booking_code(),
        user_id=vehicle.user_id,
        vehicle_id=vehicle.id,
        slot_id=slot.id,
        start_time=start_time,
        end_time=end_time,
        status="pending",
        estimated_amount=fee_info["estimated_amount_decimal"],
        notes=notes,
    )
    db.session.add(booking)
    db.session.commit()
    return booking


def list_bookings(
    user: User,
    status: str | None = None,
    slot_id: int | None = None,
    user_id_filter: int | None = None,
) -> list[Booking]:
    """List bookings for current user or all bookings for admin/attendant."""
    query = Booking.query

    if user.role not in ("admin", "attendant"):
        query = query.filter(Booking.user_id == user.id)
    elif user_id_filter is not None:
        query = query.filter(Booking.user_id == user_id_filter)

    if status:
        clean_status = status.strip().lower()
        allowed = {"pending", "approved", "rejected", "cancelled", "completed"}
        if clean_status not in allowed:
            raise ValidationError(f"Invalid booking status. Allowed: {', '.join(sorted(allowed))}.")
        query = query.filter(Booking.status == clean_status)

    if slot_id is not None:
        query = query.filter(Booking.slot_id == slot_id)

    return query.order_by(Booking.created_at.desc()).all()


def _resolve_booking_by_ref(booking_ref: str | int) -> Booking:
    """Resolve a Booking by numeric ID or booking_code without role filtering."""
    booking = None
    if isinstance(booking_ref, int) or (isinstance(booking_ref, str) and booking_ref.isdigit()):
        booking = db.session.get(Booking, int(booking_ref))
    elif isinstance(booking_ref, str):
        booking = Booking.query.filter_by(booking_code=booking_ref.strip().upper()).first()
    if not booking:
        raise NotFoundError("Booking not found.")
    return booking


def get_booking(user: User, booking_ref: str | int) -> Booking:
    """Fetch a booking by numeric id or booking_code, enforcing ownership or admin/attendant."""
    booking = _resolve_booking_by_ref(booking_ref)
    if user.role not in ("admin", "attendant") and booking.user_id != user.id:
        raise ForbiddenError("You do not have permission to view this booking.")
    return booking


def approve_booking(admin_user: User, booking_ref: str | int, remarks: str | None = None) -> Booking:
    """Approve a pending booking after re-validating slot availability."""
    booking = _resolve_booking_by_ref(booking_ref)
    if booking.status != "pending":
        raise ConflictError(f"Only pending bookings can be approved (current status: {booking.status}).")

    availability = check_slot_availability(
        slot_id=booking.slot_id,
        start_time=booking.start_time,
        end_time=booking.end_time,
        vehicle_id=booking.vehicle_id,
        exclude_booking_id=booking.id,
    )
    if not availability["available"]:
        raise ConflictError("Cannot approve booking: " + " ".join(availability["reasons"]))

    now = _utcnow()
    booking.status = "approved"
    booking.approved_by = admin_user.id
    booking.approved_at = now
    if remarks is not None:
        booking.admin_remarks = remarks

    if booking.start_time <= now < booking.end_time:
        booking.slot.status = "occupied"

    record_audit_event(admin_user, "BOOKING_APPROVED", booking.booking_code, remarks or "Approved pending booking")
    db.session.commit()
    return booking


def reject_booking(admin_user: User, booking_ref: str | int, remarks: str | None = None) -> Booking:
    """Reject a pending booking."""
    booking = _resolve_booking_by_ref(booking_ref)
    if booking.status != "pending":
        raise ConflictError(f"Only pending bookings can be rejected (current status: {booking.status}).")

    booking.status = "rejected"
    booking.approved_by = admin_user.id
    if remarks is not None:
        booking.admin_remarks = remarks

    record_audit_event(admin_user, "BOOKING_REJECTED", booking.booking_code, remarks or "Rejected pending booking")
    db.session.commit()
    return booking


def cancel_booking(user: User, booking_ref: str | int, remarks: str | None = None) -> Booking:
    """Cancel a pending or approved booking and release slot if occupied."""
    booking = get_booking(user, booking_ref)
    if booking.status not in ("pending", "approved"):
        raise ConflictError(f"Cannot cancel a booking with status '{booking.status}'.")

    booking.status = "cancelled"
    booking.cancelled_at = _utcnow()
    if remarks is not None:
        booking.admin_remarks = remarks

    if booking.payment and booking.payment.payment_status == "paid":
        booking.payment.payment_status = "refunded"

    db.session.flush()
    _sync_slot_occupancy_on_release(booking.slot)
    if user.role in ("admin", "attendant"):
        record_audit_event(user, "BOOKING_CANCELLED", booking.booking_code, remarks or "Cancelled by staff/admin")
    db.session.commit()
    return booking


def complete_booking(user: User, booking_ref: str | int) -> Booking:
    """Mark an approved booking as completed and free the slot if no longer occupied."""
    booking = get_booking(user, booking_ref)
    if booking.status != "approved":
        raise ConflictError(f"Only approved bookings can be completed (current status: {booking.status}).")

    booking.status = "completed"
    db.session.flush()
    _sync_slot_occupancy_on_release(booking.slot)
    db.session.commit()
    return booking
