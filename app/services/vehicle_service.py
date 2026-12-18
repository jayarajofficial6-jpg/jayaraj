"""Vehicle management service."""

from sqlalchemy import or_

from app.extensions import db
from app.models.booking import Booking
from app.models.user import User
from app.models.vehicle import Vehicle
from app.utils.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.utils.validators import (
    normalize_vehicle_type,
    optional_str,
    validate_vehicle_number,
)


def add_vehicle(user: User, data: dict) -> Vehicle:
    """Register a new vehicle for the authenticated user."""
    vehicle_number = validate_vehicle_number(data.get("vehicle_number", ""))
    vehicle_type = normalize_vehicle_type(data.get("vehicle_type", ""))
    brand = optional_str(data, "brand", max_length=80)
    model = optional_str(data, "model", max_length=80)
    color = optional_str(data, "color", max_length=40)
    notes = optional_str(data, "notes", max_length=255)

    if Vehicle.query.filter_by(vehicle_number=vehicle_number).first():
        raise ConflictError(f"Vehicle '{vehicle_number}' is already registered.")

    target_user_id = user.id
    if user.role == "admin" and data.get("user_id") is not None:
        try:
            target_user_id = int(data["user_id"])
        except (TypeError, ValueError):
            raise ValidationError("Field 'user_id' must be an integer.")
        if not db.session.get(User, target_user_id):
            raise NotFoundError("Target user not found.")

    vehicle = Vehicle(
        user_id=target_user_id,
        vehicle_number=vehicle_number,
        vehicle_type=vehicle_type,
        brand=brand,
        model=model,
        color=color,
        notes=notes,
    )
    db.session.add(vehicle)
    db.session.commit()
    return vehicle


def list_vehicles(
    user: User,
    user_id_filter: int | None = None,
    vehicle_type: str | None = None,
    search: str | None = None,
) -> list[Vehicle]:
    """List vehicles owned by the user (or all vehicles for admins/attendants)."""
    query = Vehicle.query

    if user.role not in ("admin", "attendant"):
        query = query.filter(Vehicle.user_id == user.id)
    elif user_id_filter is not None:
        query = query.filter(Vehicle.user_id == user_id_filter)

    if vehicle_type:
        canonical_type = normalize_vehicle_type(vehicle_type)
        query = query.filter(Vehicle.vehicle_type == canonical_type)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Vehicle.vehicle_number.ilike(pattern),
                Vehicle.brand.ilike(pattern),
                Vehicle.model.ilike(pattern),
            )
        )

    return query.order_by(Vehicle.created_at.desc()).all()


def get_vehicle(user: User, vehicle_id: int) -> Vehicle:
    """Fetch a single vehicle after enforcing ownership or admin access."""
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        raise NotFoundError("Vehicle not found.")
    if user.role != "admin" and vehicle.user_id != user.id:
        raise ForbiddenError("You do not have permission to access this vehicle.")
    return vehicle


def update_vehicle(user: User, vehicle_id: int, data: dict) -> Vehicle:
    """Update vehicle details."""
    vehicle = get_vehicle(user, vehicle_id)
    updated = False

    if "vehicle_number" in data:
        new_number = validate_vehicle_number(data.get("vehicle_number", ""))
        duplicate = Vehicle.query.filter(
            Vehicle.vehicle_number == new_number,
            Vehicle.id != vehicle.id,
        ).first()
        if duplicate:
            raise ConflictError(f"Vehicle '{new_number}' is already registered.")
        vehicle.vehicle_number = new_number
        updated = True

    if "vehicle_type" in data:
        vehicle.vehicle_type = normalize_vehicle_type(data.get("vehicle_type", ""))
        updated = True

    if "brand" in data:
        vehicle.brand = optional_str(data, "brand", max_length=80)
        updated = True

    if "model" in data:
        vehicle.model = optional_str(data, "model", max_length=80)
        updated = True

    if "color" in data:
        vehicle.color = optional_str(data, "color", max_length=40)
        updated = True

    if "notes" in data:
        vehicle.notes = optional_str(data, "notes", max_length=255)
        updated = True

    if not updated:
        raise ValidationError("No valid vehicle fields provided for update.")

    db.session.commit()
    return vehicle


def delete_vehicle(user: User, vehicle_id: int) -> None:
    """Delete a vehicle if it has no pending or approved bookings."""
    vehicle = get_vehicle(user, vehicle_id)

    active_booking = Booking.query.filter(
        Booking.vehicle_id == vehicle.id,
        Booking.status.in_(["pending", "approved"]),
    ).first()
    if active_booking:
        raise ConflictError(
            "Cannot delete a vehicle with pending or approved bookings. Cancel the booking first."
        )

    db.session.delete(vehicle)
    db.session.commit()
