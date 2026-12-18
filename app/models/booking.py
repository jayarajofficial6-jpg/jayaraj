"""Parking booking model."""

from datetime import datetime, timezone

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Booking(db.Model):
    """Parking slot reservation record."""

    __tablename__ = "bookings"
    __table_args__ = (
        db.CheckConstraint("end_time > start_time", name="chk_booking_time_range"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    booking_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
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
    start_time = db.Column(db.DateTime, nullable=False, index=True)
    end_time = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(
        db.Enum(
            "pending",
            "approved",
            "rejected",
            "cancelled",
            "completed",
            name="booking_status_enum",
        ),
        nullable=False,
        default="pending",
        index=True,
    )
    estimated_amount = db.Column(db.Numeric(10, 2), nullable=False)
    notes = db.Column(db.String(255), nullable=True)
    admin_remarks = db.Column(db.String(255), nullable=True)
    approved_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at = db.Column(db.DateTime, nullable=True)
    cancelled_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    user = db.relationship("User", foreign_keys=[user_id], back_populates="bookings")
    approver = db.relationship("User", foreign_keys=[approved_by])
    vehicle = db.relationship("Vehicle", back_populates="bookings")
    slot = db.relationship("ParkingSlot", back_populates="bookings")
    payment = db.relationship(
        "Payment",
        back_populates="booking",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_relations: bool = True) -> dict:
        """Serialize booking details."""
        data = {
            "id": self.id,
            "booking_code": self.booking_code,
            "user_id": self.user_id,
            "vehicle_id": self.vehicle_id,
            "slot_id": self.slot_id,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status,
            "estimated_amount": float(self.estimated_amount) if self.estimated_amount is not None else 0.0,
            "notes": self.notes,
            "admin_remarks": self.admin_remarks,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "cancelled_at": self.cancelled_at.isoformat() if self.cancelled_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_relations:
            data["vehicle"] = self.vehicle.to_dict() if self.vehicle else None
            data["slot"] = self.slot.to_dict() if self.slot else None
            data["user"] = (
                {
                    "id": self.user.id,
                    "full_name": self.user.full_name,
                    "email": self.user.email,
                    "phone": self.user.phone,
                }
                if self.user
                else None
            )
            data["payment_status"] = self.payment.payment_status if self.payment else "unpaid"
        return data
