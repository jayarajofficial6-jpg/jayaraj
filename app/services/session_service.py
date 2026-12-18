"""Gate entry and exit parking session service."""

from datetime import datetime, timezone
from decimal import Decimal
import json
import math
import uuid

from app.extensions import db
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.session import ParkingSession
from app.models.slot import ParkingSlot
from app.models.tariff import Tariff
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.audit_service import record_audit_event
from app.utils.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.utils.validators import (
    optional_str,
    parse_datetime,
    validate_decimal_amount,
    validate_payment_method,
    validate_payment_status,
    validate_vehicle_number,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _generate_session_code() -> str:
    stamp = _utcnow().strftime("%Y")
    suffix = uuid.uuid4().hex[:5].upper()
    return f"SES-{stamp}-{suffix}"


def _generate_receipt_no() -> str:
    stamp = _utcnow().strftime("%Y")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"RCP-{stamp}-{suffix}"


def _generate_transaction_id() -> str:
    stamp = _utcnow().strftime("%Y%m%d%H%M%S")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"TXN-{stamp}-{suffix}"


def _resolve_session(session_ref: str | int) -> ParkingSession:
    session = None
    if isinstance(session_ref, int) or (isinstance(session_ref, str) and session_ref.isdigit()):
        session = db.session.get(ParkingSession, int(session_ref))
    elif isinstance(session_ref, str):
        session = ParkingSession.query.filter_by(session_code=session_ref.strip().upper()).first()
    if not session:
        raise NotFoundError("Parking session not found.")
    return session


def _get_tariff_for_vehicle(vehicle_type: str, fallback_hourly: Decimal) -> dict:
    tariff = Tariff.query.filter_by(vehicle_type=vehicle_type, status="Active").first()
    if tariff:
        return {
            "base_charge": Decimal(str(tariff.base_charge)).quantize(Decimal("0.01")),
            "hourly_rate": Decimal(str(tariff.hourly_rate)).quantize(Decimal("0.01")),
            "grace_period_minutes": int(tariff.grace_period_minutes),
            "version": tariff.version,
        }
    return {
        "base_charge": Decimal("0.00"),
        "hourly_rate": Decimal(str(fallback_hourly)).quantize(Decimal("0.01")),
        "grace_period_minutes": 10,
        "version": "v1.0",
    }


def list_sessions(user: User, status: str | None = None, user_id_filter: int | None = None) -> list[ParkingSession]:
    """List parking sessions for driver (own vehicles) or staff/admin (all)."""
    query = ParkingSession.query.join(Vehicle, ParkingSession.vehicle_id == Vehicle.id)
    if user.role == "user":
        query = query.filter(Vehicle.user_id == user.id)
    elif user_id_filter is not None:
        query = query.filter(Vehicle.user_id == user_id_filter)

    if status and status.strip().lower() != "all":
        query = query.filter(ParkingSession.status == status.strip().title())

    return query.order_by(ParkingSession.entry_time.desc(), ParkingSession.id.desc()).all()


def record_entry(attendant_user: User, data: dict) -> ParkingSession:
    """Record a vehicle gate entry and mark the parking slot occupied."""
    reg_no = validate_vehicle_number(data.get("registration_no") or data.get("vehicle_number") or "")
    vehicle = Vehicle.query.filter_by(vehicle_number=reg_no).first()
    if not vehicle:
        raise NotFoundError(f"No registered vehicle found matching '{reg_no}'.")

    active_session = ParkingSession.query.filter_by(vehicle_id=vehicle.id, status="Active").first()
    if active_session:
        raise ConflictError(f"Vehicle '{reg_no}' already has an active parking session ({active_session.session_code}).")

    if data.get("slot_id") is None:
        raise ValidationError("Field 'slot_id' is required.")
    try:
        slot_id = int(data["slot_id"])
    except (TypeError, ValueError):
        raise ValidationError("Field 'slot_id' must be an integer.")

    slot = db.session.get(ParkingSlot, slot_id)
    if not slot:
        raise NotFoundError("Selected parking slot not found.")
    if not slot.is_active or slot.status in ("occupied", "maintenance"):
        raise ConflictError(f"Slot '{slot.slot_code}' is '{slot.status}' and cannot accept vehicle entry.")
    if slot.vehicle_type != vehicle.vehicle_type:
        raise ValidationError(
            f"Slot '{slot.slot_code}' ({slot.vehicle_type}) does not match vehicle type '{vehicle.vehicle_type}'."
        )

    linked_booking = None
    booking_ref = data.get("booking_id") or data.get("booking_code")
    if booking_ref:
        if isinstance(booking_ref, int) or (isinstance(booking_ref, str) and booking_ref.isdigit()):
            linked_booking = db.session.get(Booking, int(booking_ref))
        elif isinstance(booking_ref, str) and booking_ref.strip():
            linked_booking = Booking.query.filter_by(booking_code=booking_ref.strip().upper()).first()
        if not linked_booking:
            raise NotFoundError(f"Booking '{booking_ref}' not found.")

    if slot.status == "reserved" and (not linked_booking or linked_booking.status != "approved"):
        raise ConflictError(f"Slot '{slot.slot_code}' is reserved; a valid approved booking is required.")

    entry_time = parse_datetime(data["entry_time"], field="entry_time") if data.get("entry_time") else _utcnow()

    session = ParkingSession(
        session_code=_generate_session_code(),
        vehicle_id=vehicle.id,
        slot_id=slot.id,
        booking_id=linked_booking.id if linked_booking else None,
        entry_time=entry_time,
        status="Active",
        entry_attendant_id=attendant_user.id,
    )
    slot.status = "occupied"
    if linked_booking and linked_booking.status == "approved":
        linked_booking.status = "completed"

    db.session.add(session)
    record_audit_event(
        attendant_user,
        "SESSION_ENTRY_RECORDED",
        f"{session.session_code} ({vehicle.vehicle_number})",
        f"Slot {slot.slot_code}",
    )
    db.session.commit()
    return session


def compute_exit_preview(session_ref: str | int, data: dict) -> dict:
    """Calculate fee breakdown for an active parking session exit."""
    session = _resolve_session(session_ref)
    exit_time = parse_datetime(data["exit_time"], field="exit_time") if data.get("exit_time") else _utcnow()
    if exit_time < session.entry_time:
        raise ValidationError("Exit time cannot occur before entry time.")

    tariff_info = _get_tariff_for_vehicle(
        session.vehicle.vehicle_type,
        session.slot.hourly_rate,
    )

    total_minutes = max(0, int(math.ceil((exit_time - session.entry_time).total_seconds() / 60)))
    grace = tariff_info["grace_period_minutes"]
    billable_minutes = max(0, total_minutes - grace)
    billable_hours = 0 if billable_minutes == 0 else int(math.ceil(billable_minutes / 60))

    extra = validate_decimal_amount(data.get("additional_charges", 0), field="additional_charges", allow_zero=True)
    discount = validate_decimal_amount(data.get("discount", 0), field="discount", allow_zero=True)

    raw_total = (
        tariff_info["base_charge"]
        + (Decimal(billable_hours) * tariff_info["hourly_rate"])
        + extra
        - discount
    )
    amount_due = max(Decimal("0.00"), raw_total).quantize(Decimal("0.01"))

    return {
        "session_id": session.id,
        "session_code": session.session_code,
        "entry_time": session.entry_time.isoformat(),
        "exit_time": exit_time.isoformat(),
        "vehicle_type": session.vehicle.vehicle_type,
        "total_minutes": total_minutes,
        "grace_period_minutes": grace,
        "billable_hours": billable_hours,
        "base_charge": float(tariff_info["base_charge"]),
        "hourly_rate": float(tariff_info["hourly_rate"]),
        "additional_charges": float(extra),
        "discount": float(discount),
        "amount_due": float(amount_due),
        "tariff_version": tariff_info["version"],
    }


def record_exit(attendant_user: User, session_ref: str | int, data: dict) -> dict:
    """Close an active parking session, release slot, and record payment + receipt."""
    session = _resolve_session(session_ref)
    if session.status != "Active":
        raise ConflictError("Parking session is already closed.")

    preview = compute_exit_preview(session.id, data)
    exit_time = parse_datetime(preview["exit_time"], field="exit_time")

    raw_method = str(data.get("payment_method") or data.get("method") or "upi").strip().lower()
    if raw_method in ("card (pos)", "pos"):
        raw_method = "card"
    elif raw_method == "net banking":
        raw_method = "netbanking"
    payment_method = validate_payment_method(raw_method)

    raw_status = str(data.get("payment_status") or "paid").strip().lower()
    if raw_status == "successful":
        raw_status = "paid"
    payment_status = validate_payment_status(raw_status)

    amount_due = Decimal(str(preview["amount_due"])).quantize(Decimal("0.01"))
    amount_paid = (
        validate_decimal_amount(data["amount_paid"], field="amount_paid", allow_zero=True)
        if data.get("amount_paid") is not None
        else amount_due
    )
    discount_val = Decimal(str(preview["discount"])).quantize(Decimal("0.01"))

    if payment_status == "paid" and amount_paid < amount_due and discount_val <= Decimal("0.00"):
        raise ValidationError("Payment cannot be marked paid when amount is less than calculated fee.")

    session.exit_time = exit_time
    session.calculated_fee = amount_due
    session.status = "Closed"
    session.exit_attendant_id = attendant_user.id

    if session.slot:
        session.slot.status = "available"

    receipt_no = _generate_receipt_no() if payment_status == "paid" else None
    reference_no = optional_str(data, "reference_no", max_length=60) or f"REF-{uuid.uuid4().hex[:6].upper()}"
    snapshot = json.dumps(
        {
            "vehicleType": preview["vehicle_type"],
            "baseCharge": preview["base_charge"],
            "hourlyRate": preview["hourly_rate"],
            "gracePeriodMinutes": preview["grace_period_minutes"],
        }
    )

    payment = Payment(
        transaction_id=_generate_transaction_id(),
        receipt_no=receipt_no,
        session_id=session.id,
        user_id=session.vehicle.user_id,
        amount=amount_paid,
        discount=discount_val,
        additional_charges=Decimal(str(preview["additional_charges"])).quantize(Decimal("0.01")),
        payment_method=payment_method,
        reference_no=reference_no,
        payment_status=payment_status,
        applied_rate_snapshot=snapshot,
        paid_at=exit_time if payment_status == "paid" else None,
    )
    db.session.add(payment)
    record_audit_event(
        attendant_user,
        "SESSION_EXIT_RECORDED",
        session.session_code,
        f"Fee {amount_due}, Payment {payment_status}",
    )
    db.session.commit()

    return {
        "session": session.to_dict(),
        "payment": payment.to_dict(),
        "fee_breakdown": preview,
    }


def get_receipt(user: User, receipt_no: str) -> Payment:
    """Fetch a payment receipt by receipt_no or session_code."""
    clean = receipt_no.strip().upper()
    payment = Payment.query.filter_by(receipt_no=clean).first()
    if not payment:
        session = ParkingSession.query.filter_by(session_code=clean).first()
        if session and session.payment:
            payment = session.payment
    if not payment:
        raise NotFoundError("Receipt record not found.")
    if user.role == "user" and payment.user_id != user.id:
        raise ForbiddenError("You do not have permission to view this receipt.")
    return payment
