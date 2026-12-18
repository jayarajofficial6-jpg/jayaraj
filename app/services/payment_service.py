"""Payment calculation and transaction management service."""

from datetime import datetime, timezone
import uuid

from app.extensions import db
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.slot import ParkingSlot
from app.models.user import User
from app.services.booking_service import calculate_parking_fee
from app.utils.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.utils.validators import (
    parse_datetime,
    validate_payment_method,
    validate_payment_status,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _generate_transaction_id() -> str:
    stamp = _utcnow().strftime("%Y%m%d%H%M%S")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"TXN-{stamp}-{suffix}"


def calculate_fee_quote(user: User, data: dict) -> dict:
    """Calculate parking fee either for an existing booking_id or a slot + time window."""
    if data.get("booking_id") is not None:
        try:
            booking_id = int(data["booking_id"])
        except (TypeError, ValueError):
            raise ValidationError("Field 'booking_id' must be an integer.")
        booking = db.session.get(Booking, booking_id)
        if not booking:
            raise NotFoundError("Booking not found.")
        if user.role != "admin" and booking.user_id != user.id:
            raise ForbiddenError("You do not have permission to view this booking's fee.")

        fee = calculate_parking_fee(
            booking.slot.hourly_rate,
            booking.start_time,
            booking.end_time,
        )
        return {
            "booking_id": booking.id,
            "booking_code": booking.booking_code,
            "slot_code": booking.slot.slot_code,
            "duration_minutes": fee["duration_minutes"],
            "billed_hours": fee["billed_hours"],
            "hourly_rate": fee["hourly_rate"],
            "amount": float(booking.estimated_amount),
        }

    if data.get("slot_id") is None or not data.get("start_time") or not data.get("end_time"):
        raise ValidationError("Provide either 'booking_id' or ('slot_id', 'start_time', 'end_time').")

    try:
        slot_id = int(data["slot_id"])
    except (TypeError, ValueError):
        raise ValidationError("Field 'slot_id' must be an integer.")

    slot = db.session.get(ParkingSlot, slot_id)
    if not slot:
        raise NotFoundError("Parking slot not found.")

    start_time = parse_datetime(data.get("start_time"), field="start_time")
    end_time = parse_datetime(data.get("end_time"), field="end_time")
    fee = calculate_parking_fee(slot.hourly_rate, start_time, end_time)
    return {
        "slot_id": slot.id,
        "slot_code": slot.slot_code,
        "duration_minutes": fee["duration_minutes"],
        "billed_hours": fee["billed_hours"],
        "hourly_rate": fee["hourly_rate"],
        "amount": fee["estimated_amount"],
    }


def process_payment(user: User, data: dict) -> Payment:
    """Create or retry payment for a booking."""
    if data.get("booking_id") is None:
        raise ValidationError("Field 'booking_id' is required.")

    try:
        booking_id = int(data["booking_id"])
    except (TypeError, ValueError):
        raise ValidationError("Field 'booking_id' must be an integer.")

    payment_method = validate_payment_method(data.get("payment_method", ""))
    requested_status = (
        validate_payment_status(data["payment_status"])
        if data.get("payment_status") is not None
        else "paid"
    )
    if requested_status not in ("paid", "pending", "failed"):
        raise ValidationError("Initial payment_status must be 'paid', 'pending', or 'failed'.")

    booking = db.session.get(Booking, booking_id)
    if not booking:
        raise NotFoundError("Booking not found.")
    if user.role != "admin" and booking.user_id != user.id:
        raise ForbiddenError("You can only pay for your own bookings.")
    if booking.status in ("rejected", "cancelled"):
        raise ConflictError(f"Cannot make a payment for a {booking.status} booking.")

    existing = Payment.query.filter_by(booking_id=booking.id).first()
    if existing:
        if existing.payment_status == "paid":
            raise ConflictError("This booking has already been paid.")
        if existing.payment_status == "refunded":
            raise ConflictError("Payment for this booking has already been refunded.")

        existing.transaction_id = _generate_transaction_id()
        existing.payment_method = payment_method
        existing.payment_status = requested_status
        existing.amount = booking.estimated_amount
        existing.paid_at = _utcnow() if requested_status == "paid" else None
        db.session.commit()
        return existing

    payment = Payment(
        transaction_id=_generate_transaction_id(),
        booking_id=booking.id,
        user_id=booking.user_id,
        amount=booking.estimated_amount,
        payment_method=payment_method,
        payment_status=requested_status,
        paid_at=_utcnow() if requested_status == "paid" else None,
    )
    db.session.add(payment)
    db.session.commit()
    return payment


def list_payments(
    user: User,
    payment_status: str | None = None,
    user_id_filter: int | None = None,
) -> list[Payment]:
    """List payment history for the user or all payments for admin."""
    query = Payment.query

    if user.role != "admin":
        query = query.filter(Payment.user_id == user.id)
    elif user_id_filter is not None:
        query = query.filter(Payment.user_id == user_id_filter)

    if payment_status:
        query = query.filter(Payment.payment_status == validate_payment_status(payment_status))

    return query.order_by(Payment.created_at.desc()).all()


def get_payment(user: User, payment_id: int) -> Payment:
    """Get payment record by ID."""
    payment = db.session.get(Payment, payment_id)
    if not payment:
        raise NotFoundError("Payment record not found.")
    if user.role != "admin" and payment.user_id != user.id:
        raise ForbiddenError("You do not have permission to view this payment.")
    return payment


def get_payment_by_booking(user: User, booking_id: int) -> Payment:
    """Get payment record associated with a booking ID."""
    booking = db.session.get(Booking, booking_id)
    if not booking:
        raise NotFoundError("Booking not found.")
    if user.role != "admin" and booking.user_id != user.id:
        raise ForbiddenError("You do not have permission to view this payment.")
    if not booking.payment:
        raise NotFoundError("No payment found for this booking.")
    return booking.payment


def update_payment_status(payment_id: int, new_status: str) -> Payment:
    """Admin-only update of payment status."""
    payment = db.session.get(Payment, payment_id)
    if not payment:
        raise NotFoundError("Payment record not found.")

    clean_status = validate_payment_status(new_status)
    payment.payment_status = clean_status
    if clean_status == "paid" and payment.paid_at is None:
        payment.paid_at = _utcnow()
    elif clean_status != "paid":
        payment.paid_at = None

    db.session.commit()
    return payment
