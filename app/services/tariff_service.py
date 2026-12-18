"""Parking tariff management service."""

from decimal import Decimal

from app.extensions import db
from app.models.tariff import Tariff
from app.models.user import User
from app.services.audit_service import record_audit_event
from app.utils.errors import NotFoundError, ValidationError
from app.utils.validators import optional_str, validate_decimal_amount


DEFAULT_TARIFFS = [
    ("two_wheeler", Decimal("20.00"), Decimal("10.00"), 10, "v1.2"),
    ("four_wheeler", Decimal("40.00"), Decimal("20.00"), 10, "v1.2"),
    ("suv", Decimal("60.00"), Decimal("30.00"), 10, "v1.2"),
    ("ev", Decimal("50.00"), Decimal("20.00"), 15, "v1.2"),
    ("heavy", Decimal("80.00"), Decimal("40.00"), 10, "v1.2"),
]


def ensure_default_tariffs() -> None:
    """Seed default tariffs if none exist."""
    if Tariff.query.count() > 0:
        return
    for vtype, base_c, hourly, grace, ver in DEFAULT_TARIFFS:
        db.session.add(
            Tariff(
                vehicle_type=vtype,
                base_charge=base_c,
                hourly_rate=hourly,
                grace_period_minutes=grace,
                version=ver,
                status="Active",
            )
        )
    db.session.commit()


def list_tariffs() -> list[Tariff]:
    """Return all tariffs."""
    return Tariff.query.order_by(Tariff.id.asc()).all()


def update_tariff(tariff_id: int, data: dict, actor: User | None = None) -> Tariff:
    """Update pricing parameters for a tariff rule."""
    tariff = db.session.get(Tariff, tariff_id)
    if not tariff:
        raise NotFoundError("Tariff not found.")

    if "base_charge" in data:
        tariff.base_charge = validate_decimal_amount(data["base_charge"], field="base_charge", allow_zero=True)
    if "hourly_rate" in data:
        tariff.hourly_rate = validate_decimal_amount(data["hourly_rate"], field="hourly_rate", allow_zero=True)
    if "grace_period_minutes" in data:
        try:
            grace = int(data["grace_period_minutes"])
        except (TypeError, ValueError):
            raise ValidationError("Field 'grace_period_minutes' must be an integer.")
        if grace < 0:
            raise ValidationError("Field 'grace_period_minutes' cannot be negative.")
        tariff.grace_period_minutes = grace
    if "version" in data:
        ver = optional_str(data, "version", max_length=30)
        if not ver:
            raise ValidationError("Field 'version' cannot be empty.")
        tariff.version = ver
    if "status" in data:
        st = optional_str(data, "status", max_length=20)
        if st not in ("Active", "Inactive"):
            raise ValidationError("Field 'status' must be 'Active' or 'Inactive'.")
        tariff.status = st

    record_audit_event(
        actor,
        "TARIFF_UPDATED",
        tariff.vehicle_type,
        f"Base {tariff.base_charge}, Hourly {tariff.hourly_rate}",
    )
    db.session.commit()
    return tariff
