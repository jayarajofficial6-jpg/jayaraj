"""Parking zone management service."""

from app.extensions import db
from app.models.user import User
from app.models.zone import ParkingZone
from app.services.audit_service import record_audit_event
from app.utils.errors import ConflictError, NotFoundError, ValidationError
from app.utils.validators import optional_str, require_non_empty_str


def list_zones() -> list[ParkingZone]:
    """Return all parking zones ordered by code."""
    return ParkingZone.query.order_by(ParkingZone.code.asc()).all()


def get_zone(zone_id: int) -> ParkingZone:
    """Get a single parking zone by ID."""
    zone = db.session.get(ParkingZone, zone_id)
    if not zone:
        raise NotFoundError("Parking zone not found.")
    return zone


def create_zone(data: dict, actor: User | None = None) -> ParkingZone:
    """Create a new parking zone."""
    code = require_non_empty_str(data, "code", max_length=30).upper()
    name = require_non_empty_str(data, "name", max_length=120)
    location = optional_str(data, "location", max_length=200) or ""
    status = optional_str(data, "status", max_length=20) or "Active"

    try:
        capacity = int(data.get("capacity", 0))
    except (TypeError, ValueError):
        raise ValidationError("Field 'capacity' must be a positive integer.")
    if capacity <= 0:
        raise ValidationError("Field 'capacity' must be greater than 0.")

    if ParkingZone.query.filter_by(code=code).first():
        raise ConflictError(f"Zone code '{code}' already exists.")

    zone = ParkingZone(
        code=code,
        name=name,
        location=location,
        capacity=capacity,
        status=status,
    )
    db.session.add(zone)
    record_audit_event(actor, "ZONE_CREATED", code, name)
    db.session.commit()
    return zone
