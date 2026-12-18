"""Admin dashboard aggregation and user management service."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func

from app.extensions import db
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.slot import ParkingSlot
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.audit_service import record_audit_event
from app.services.slot_service import get_slot_availability_summary
from app.utils.errors import NotFoundError, ValidationError


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_admin_dashboard_summary() -> dict:
    """Collect counts and revenue metrics for the admin dashboard."""
    total_users = db.session.query(func.count(User.id)).filter(User.role == "user").scalar() or 0
    total_admins = db.session.query(func.count(User.id)).filter(User.role == "admin").scalar() or 0
    total_vehicles = db.session.query(func.count(Vehicle.id)).scalar() or 0

    vehicle_type_rows = (
        db.session.query(Vehicle.vehicle_type, func.count(Vehicle.id))
        .group_by(Vehicle.vehicle_type)
        .all()
    )
    vehicles_by_type = {vtype: count for vtype, count in vehicle_type_rows}

    slot_summary = get_slot_availability_summary()

    booking_rows = (
        db.session.query(Booking.status, func.count(Booking.id))
        .group_by(Booking.status)
        .all()
    )
    booking_counts = {
        "pending": 0,
        "approved": 0,
        "rejected": 0,
        "cancelled": 0,
        "completed": 0,
    }
    for st, count in booking_rows:
        booking_counts[st] = count
    total_bookings = sum(booking_counts.values())

    paid_sum = (
        db.session.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.payment_status == "paid")
        .scalar()
    )
    pending_sum = (
        db.session.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.payment_status == "pending")
        .scalar()
    )
    refunded_sum = (
        db.session.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.payment_status == "refunded")
        .scalar()
    )

    today_start = _utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_revenue = (
        db.session.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(
            Payment.payment_status == "paid",
            Payment.paid_at >= today_start,
        )
        .scalar()
    )

    total_transactions = db.session.query(func.count(Payment.id)).scalar() or 0
    paid_transactions = (
        db.session.query(func.count(Payment.id))
        .filter(Payment.payment_status == "paid")
        .scalar()
        or 0
    )

    recent_bookings = (
        Booking.query.order_by(Booking.created_at.desc()).limit(5).all()
    )
    recent_payments = (
        Payment.query.order_by(Payment.created_at.desc()).limit(5).all()
    )

    return {
        "users": {
            "total_registered_users": total_users,
            "total_admins": total_admins,
        },
        "vehicles": {
            "total_vehicles": total_vehicles,
            "by_vehicle_type": vehicles_by_type,
        },
        "parking_slots": slot_summary,
        "bookings": {
            "total_bookings": total_bookings,
            "pending_requests": booking_counts["pending"],
            "approved_bookings": booking_counts["approved"],
            "completed_bookings": booking_counts["completed"],
            "cancelled_bookings": booking_counts["cancelled"],
            "rejected_bookings": booking_counts["rejected"],
        },
        "revenue_summary": {
            "total_revenue": float(Decimal(str(paid_sum)).quantize(Decimal("0.01"))),
            "today_revenue": float(Decimal(str(today_revenue)).quantize(Decimal("0.01"))),
            "pending_revenue": float(Decimal(str(pending_sum)).quantize(Decimal("0.01"))),
            "refunded_amount": float(Decimal(str(refunded_sum)).quantize(Decimal("0.01"))),
            "total_transactions": total_transactions,
            "paid_transactions": paid_transactions,
        },
        "recent_bookings": [b.to_dict() for b in recent_bookings],
        "recent_payments": [p.to_dict() for p in recent_payments],
    }


def list_all_users(role: str | None = None) -> list[User]:
    """List registered users for admin review."""
    query = User.query
    if role:
        clean_role = role.strip().lower()
        if clean_role not in ("user", "attendant", "admin"):
            raise ValidationError("Invalid role filter. Allowed: user, attendant, admin.")
        query = query.filter(User.role == clean_role)
    return query.order_by(User.created_at.desc()).all()


def set_user_active_status(user_id: int, is_active: bool, actor: User | None = None) -> User:
    """Activate or deactivate a user account."""
    if not isinstance(is_active, bool):
        raise ValidationError("Field 'is_active' must be a boolean.")
    user = db.session.get(User, user_id)
    if not user:
        raise NotFoundError("User not found.")
    user.is_active = is_active
    record_audit_event(
        actor,
        "USER_ACTIVATED" if is_active else "USER_DEACTIVATED",
        f"{user.full_name} (ID: {user.id})",
        "Status updated via Admin Users panel",
    )
    db.session.commit()
    return user


def set_user_role(user_id: int, role: str, actor: User | None = None) -> User:
    """Update a user's role (user, attendant, admin)."""
    clean_role = str(role or "").strip().lower()
    if clean_role not in ("user", "attendant", "admin"):
        raise ValidationError("Invalid role. Allowed: user, attendant, admin.")
    user = db.session.get(User, user_id)
    if not user:
        raise NotFoundError("User not found.")
    old_role = user.role
    user.role = clean_role
    record_audit_event(
        actor,
        "ROLE_CHANGED",
        f"{user.full_name} (ID: {user.id})",
        f"{old_role} -> {clean_role}",
    )
    db.session.commit()
    return user
