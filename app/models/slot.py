"""Parking slot model."""

from datetime import datetime, timezone
from decimal import Decimal

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ParkingSlot(db.Model):
    """Physical parking slot categorized by vehicle type."""

    __tablename__ = "parking_slots"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    slot_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    floor = db.Column(db.String(30), nullable=False, default="Ground")
    zone = db.Column(db.String(60), nullable=False, default="A")
    zone_id = db.Column(
        db.Integer,
        db.ForeignKey("parking_zones.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    vehicle_type = db.Column(
        db.Enum("two_wheeler", "four_wheeler", "suv", "ev", "heavy", name="slot_vehicle_type_enum"),
        nullable=False,
        index=True,
    )
    hourly_rate = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("20.00"))
    status = db.Column(
        db.Enum("available", "occupied", "reserved", "maintenance", name="slot_status_enum"),
        nullable=False,
        default="available",
        index=True,
    )
    maintenance_note = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    zone_obj = db.relationship("ParkingZone", back_populates="slots")
    bookings = db.relationship(
        "Booking",
        back_populates="slot",
        cascade="all, delete-orphan",
        lazy="select",
    )
    sessions = db.relationship(
        "ParkingSession",
        back_populates="slot",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def to_dict(self) -> dict:
        """Serialize parking slot details."""
        return {
            "id": self.id,
            "slot_code": self.slot_code,
            "floor": self.floor,
            "zone": self.zone,
            "zone_id": self.zone_id,
            "zone_name": self.zone_obj.name if self.zone_obj else self.zone,
            "vehicle_type": self.vehicle_type,
            "hourly_rate": float(self.hourly_rate) if self.hourly_rate is not None else 0.0,
            "status": self.status,
            "maintenance_note": self.maintenance_note,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
