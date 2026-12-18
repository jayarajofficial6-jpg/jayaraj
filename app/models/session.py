"""Gate parking session model (entry/exit tracking)."""

from datetime import datetime, timezone
from decimal import Decimal

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ParkingSession(db.Model):
    """Tracks physical vehicle entry and exit at a parking gate."""

    __tablename__ = "parking_sessions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    session_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    vehicle_id = db.Column(
        db.Integer,
        db.ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    slot_id = db.Column(
        db.Integer,
        db.ForeignKey("parking_slots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    booking_id = db.Column(
        db.Integer,
        db.ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
    )
    entry_time = db.Column(db.DateTime, nullable=False, default=_utcnow)
    exit_time = db.Column(db.DateTime, nullable=True)
    calculated_fee = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    status = db.Column(
        db.Enum("Active", "Closed", "Cancelled", name="session_status_enum"),
        nullable=False,
        default="Active",
        index=True,
    )
    entry_attendant_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    exit_attendant_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    vehicle = db.relationship("Vehicle", back_populates="sessions")
    slot = db.relationship("ParkingSlot", back_populates="sessions")
    booking = db.relationship("Booking")
    entry_attendant = db.relationship("User", foreign_keys=[entry_attendant_id])
    exit_attendant = db.relationship("User", foreign_keys=[exit_attendant_id])
    payment = db.relationship(
        "Payment",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        zone_name = (
            self.slot.zone_obj.name
            if (self.slot and self.slot.zone_obj)
            else (self.slot.zone if self.slot else "-")
        )
        return {
            "id": self.id,
            "session_code": self.session_code,
            "vehicle_id": self.vehicle_id,
            "user_id": self.vehicle.user_id if self.vehicle else None,
            "driver_name": self.vehicle.owner.full_name if (self.vehicle and self.vehicle.owner) else "-",
            "registration_no": self.vehicle.vehicle_number if self.vehicle else "-",
            "vehicle_type": self.vehicle.vehicle_type if self.vehicle else "-",
            "slot_id": self.slot_id,
            "slot_code": self.slot.slot_code if self.slot else "-",
            "zone_id": self.slot.zone_id if self.slot else None,
            "zone_name": zone_name,
            "booking_id": self.booking_id,
            "entry_time": self.entry_time.isoformat() if self.entry_time else None,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "calculated_fee": float(self.calculated_fee) if self.calculated_fee is not None else 0.0,
            "status": self.status,
            "entry_attendant_id": self.entry_attendant_id,
            "entry_attendant_name": self.entry_attendant.full_name if self.entry_attendant else "-",
            "payment_status": self.payment.payment_status if self.payment else "pending",
            "payment_method": self.payment.payment_method if self.payment else "-",
            "receipt_no": self.payment.receipt_no if self.payment else None,
        }
