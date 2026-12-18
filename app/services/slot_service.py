"""Parking slot management service."""

from datetime import datetime, timezone

from sqlalchemy import func

from app.extensions import db
from app.models.booking import Booking
from app.models.slot import ParkingSlot
from app.models.user import User
from app.models.zone import ParkingZone
from app.services.audit_service import record_audit_event
from app.utils.errors import ConflictError, NotFoundError, ValidationError
from app.utils.validators import (
    normalize_vehicle_type,
    optional_str,
    require_non_empty_str,
    validate_decimal_amount,
    validate_slot_status,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def create_slot(data: dict, actor: User | None = None) -> ParkingSlot:
    """Create a new parking slot."""
    slot_code = require_non_empty_str(data, "slot_code", max_length=20).upper()
    vehicle_type = normalize_vehicle_type(data.get("vehicle_type", ""))
    hourly_rate = validate_decimal_amount(data.get("hourly_rate", "20.00"), field="hourly_rate")
    floor = (
        require_non_empty_str(data, "floor", max_length=30)
        if data.get("floor") is not None
        else "Ground"
    )
    zone_id = None
    if data.get("zone_id") is not None and str(data.get("zone_id")).strip() != "":
        try:
            zone_id = int(data["zone_id"])
        except (TypeError, ValueError):
            raise ValidationError("Field 'zone_id' must be an integer.")
        zone_obj = db.session.get(ParkingZone, zone_id)
        if not zone_obj:
            raise NotFoundError("Parking zone not found.")
        zone = zone_obj.name
    else:
        zone = (
            require_non_empty_str(data, "zone", max_length=60)
            if data.get("zone") is not None
            else "A"
        )
    status = (
        validate_slot_status(data["status"])
        if data.get("status") is not None
        else "available"
    )
    maintenance_note = optional_str(data, "maintenance_note", max_length=255)
    is_active = bool(data.get("is_active", True))

    if ParkingSlot.query.filter_by(slot_code=slot_code).first():
        raise ConflictError(f"Parking slot '{slot_code}' already exists.")

    slot = ParkingSlot(
        slot_code=slot_code,
        floor=floor,
        zone=zone,
        zone_id=zone_id,
        vehicle_type=vehicle_type,
        hourly_rate=hourly_rate,
        status=status,
        maintenance_note=maintenance_note,
        is_active=is_active,
    )
    db.session.add(slot)
    record_audit_event(actor, "SLOT_CREATED", slot_code, f"{vehicle_type} in {zone}")
    db.session.commit()
    return slot


def list_slots(
    status: str | None = None,
    vehicle_type: str | None = None,
    floor: str | None = None,
    zone: str | None = None,
    is_active: bool | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
) -> list[dict]:
    """List parking slots with optional attribute and time-window availability filters."""
    query = ParkingSlot.query

    if status:
        query = query.filter(ParkingSlot.status == validate_slot_status(status))
    if vehicle_type:
        query = query.filter(ParkingSlot.vehicle_type == normalize_vehicle_type(vehicle_type))
    if floor and floor.strip():
        query = query.filter(ParkingSlot.floor.ilike(floor.strip()))
    if zone and zone.strip():
        query = query.filter(ParkingSlot.zone.ilike(zone.strip()))
    if is_active is not None:
        query = query.filter(ParkingSlot.is_active == is_active)

    slots = query.order_by(ParkingSlot.floor.asc(), ParkingSlot.zone.asc(), ParkingSlot.slot_code.asc()).all()

    busy_slot_ids: set[int] = set()
    if start_time is not None and end_time is not None:
        if end_time <= start_time:
            raise ValidationError("end_time must be after start_time.")
        overlapping = (
            db.session.query(Booking.slot_id)
            .filter(
                Booking.status.in_(["pending", "approved"]),
                Booking.start_time < end_time,
                Booking.end_time > start_time,
            )
            .distinct()
            .all()
        )
        busy_slot_ids = {row[0] for row in overlapping}

    now = _utcnow()
    results = []
    for slot in slots:
        item = slot.to_dict()
        if start_time is not None and end_time is not None:
            manually_occupied_now = (
                slot.status == "occupied" and start_time <= now and end_time > now
            )
            item["is_available_for_window"] = (
                slot.is_active
                and slot.status != "maintenance"
                and not manually_occupied_now
                and slot.id not in busy_slot_ids
            )
        results.append(item)
    return results


def get_slot(slot_id: int) -> ParkingSlot:
    """Fetch a single parking slot by ID."""
    slot = db.session.get(ParkingSlot, slot_id)
    if not slot:
        raise NotFoundError("Parking slot not found.")
    return slot


def update_slot(slot_id: int, data: dict, actor: User | None = None) -> ParkingSlot:
    """Update parking slot configuration or status."""
    slot = get_slot(slot_id)
    updated = False

    if "slot_code" in data:
        new_code = require_non_empty_str(data, "slot_code", max_length=20).upper()
        duplicate = ParkingSlot.query.filter(
            ParkingSlot.slot_code == new_code,
            ParkingSlot.id != slot.id,
        ).first()
        if duplicate:
            raise ConflictError(f"Parking slot '{new_code}' already exists.")
        slot.slot_code = new_code
        updated = True

    if "floor" in data:
        slot.floor = require_non_empty_str(data, "floor", max_length=30)
        updated = True

    if "zone" in data:
        slot.zone = require_non_empty_str(data, "zone", max_length=60)
        updated = True

    if "zone_id" in data and data["zone_id"] is not None:
        try:
            zid = int(data["zone_id"])
        except (TypeError, ValueError):
            raise ValidationError("Field 'zone_id' must be an integer.")
        zone_obj = db.session.get(ParkingZone, zid)
        if not zone_obj:
            raise NotFoundError("Parking zone not found.")
        slot.zone_id = zid
        slot.zone = zone_obj.name
        updated = True

    if "vehicle_type" in data:
        slot.vehicle_type = normalize_vehicle_type(data.get("vehicle_type", ""))
        updated = True

    if "hourly_rate" in data:
        slot.hourly_rate = validate_decimal_amount(data.get("hourly_rate"), field="hourly_rate")
        updated = True

    if "status" in data:
        new_status = validate_slot_status(data.get("status", ""))
        if slot.status == "occupied" and new_status == "maintenance":
            raise ConflictError("Cannot mark an occupied slot unavailable until the active session closes.")
        slot.status = new_status
        if new_status != "maintenance":
            slot.maintenance_note = None
        updated = True

    if "maintenance_note" in data:
        slot.maintenance_note = optional_str(data, "maintenance_note", max_length=255)
        updated = True

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise ValidationError("Field 'is_active' must be a boolean.")
        slot.is_active = data["is_active"]
        updated = True

    if not updated:
        raise ValidationError("No valid parking slot fields provided for update.")

    if "status" in data:
        record_audit_event(
            actor,
            "SLOT_STATUS_UPDATED",
            slot.slot_code,
            f"Changed to {slot.status}" + (f": {slot.maintenance_note}" if slot.maintenance_note else ""),
        )
    db.session.commit()
    return slot


def delete_slot(slot_id: int) -> None:
    """Delete a parking slot if it has no pending or approved bookings."""
    slot = get_slot(slot_id)

    active_booking = Booking.query.filter(
        Booking.slot_id == slot.id,
        Booking.status.in_(["pending", "approved"]),
    ).first()
    if active_booking:
        raise ConflictError(
            "Cannot delete a parking slot that has pending or approved bookings."
        )

    db.session.delete(slot)
    db.session.commit()


def get_slot_availability_summary() -> dict:
    """Return slot counts by status and categorized by vehicle type."""
    status_rows = (
        db.session.query(ParkingSlot.status, func.count(ParkingSlot.id))
        .group_by(ParkingSlot.status)
        .all()
    )
    status_counts = {"available": 0, "occupied": 0, "reserved": 0, "maintenance": 0}
    for st, count in status_rows:
        status_counts[st] = count

    category_rows = (
        db.session.query(
            ParkingSlot.vehicle_type,
            ParkingSlot.status,
            func.count(ParkingSlot.id),
        )
        .group_by(ParkingSlot.vehicle_type, ParkingSlot.status)
        .all()
    )

    by_vehicle_type: dict[str, dict] = {}
    for vtype, st, count in category_rows:
        bucket = by_vehicle_type.setdefault(
            vtype,
            {"total": 0, "available": 0, "occupied": 0, "reserved": 0, "maintenance": 0},
        )
        bucket[st] = count
        bucket["total"] += count

    total = sum(status_counts.values())
    return {
        "total_slots": total,
        "available_slots": status_counts["available"],
        "occupied_slots": status_counts["occupied"],
        "reserved_slots": status_counts["reserved"],
        "maintenance_slots": status_counts["maintenance"],
        "by_vehicle_type": by_vehicle_type,
    }
