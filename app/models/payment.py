"""Payment model."""

from datetime import datetime, timezone
import json

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Payment(db.Model):
    """Payment transaction linked to a parking booking or gate session."""

    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    transaction_id = db.Column(db.String(40), unique=True, nullable=False, index=True)
    receipt_no = db.Column(db.String(40), unique=True, nullable=True, index=True)
    booking_id = db.Column(
        db.Integer,
        db.ForeignKey("bookings.id", ondelete="CASCADE"),
        unique=True,
        nullable=True,
    )
    session_id = db.Column(
        db.Integer,
        db.ForeignKey("parking_sessions.id", ondelete="CASCADE"),
        unique=True,
        nullable=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    discount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    additional_charges = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    payment_method = db.Column(
        db.Enum("card", "upi", "cash", "netbanking", "wallet", name="payment_method_enum"),
        nullable=False,
    )
    reference_no = db.Column(db.String(60), nullable=True)
    payment_status = db.Column(
        db.Enum("pending", "paid", "failed", "refunded", name="payment_status_enum"),
        nullable=False,
        default="pending",
        index=True,
    )
    applied_rate_snapshot = db.Column(db.Text, nullable=True)
    paid_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    booking = db.relationship("Booking", back_populates="payment")
    session = db.relationship("ParkingSession", back_populates="payment")
    user = db.relationship("User", back_populates="payments")

    def to_dict(self, include_relations: bool = True) -> dict:
        """Serialize payment details."""
        snapshot = None
        if self.applied_rate_snapshot:
            try:
                snapshot = json.loads(self.applied_rate_snapshot)
            except (TypeError, ValueError):
                snapshot = None

        data = {
            "id": self.id,
            "transaction_id": self.transaction_id,
            "receipt_no": self.receipt_no,
            "booking_id": self.booking_id,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "amount": float(self.amount) if self.amount is not None else 0.0,
            "discount": float(self.discount) if self.discount is not None else 0.0,
            "additional_charges": float(self.additional_charges) if self.additional_charges is not None else 0.0,
            "payment_method": self.payment_method,
            "reference_no": self.reference_no,
            "payment_status": self.payment_status,
            "applied_rate_snapshot": snapshot,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_relations and self.booking:
            data["booking"] = {
                "id": self.booking.id,
                "booking_code": self.booking.booking_code,
                "slot_id": self.booking.slot_id,
                "status": self.booking.status,
                "start_time": self.booking.start_time.isoformat() if self.booking.start_time else None,
                "end_time": self.booking.end_time.isoformat() if self.booking.end_time else None,
            }
        if include_relations and self.session:
            data["session"] = {
                "id": self.session.id,
                "session_code": self.session.session_code,
                "entry_time": self.session.entry_time.isoformat() if self.session.entry_time else None,
                "exit_time": self.session.exit_time.isoformat() if self.session.exit_time else None,
                "registration_no": self.session.vehicle.vehicle_number if self.session.vehicle else None,
                "vehicle_type": self.session.vehicle.vehicle_type if self.session.vehicle else None,
                "slot_code": self.session.slot.slot_code if self.session.slot else None,
                "zone_id": self.session.slot.zone_id if self.session.slot else None,
                "zone_name": self.session.slot.zone_obj.name if (self.session.slot and self.session.slot.zone_obj) else (self.session.slot.zone if self.session.slot else None),
            }
        return data
