"""Payment model."""

from datetime import datetime, timezone

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Payment(db.Model):
    """Payment transaction linked to a parking booking."""

    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    transaction_id = db.Column(db.String(40), unique=True, nullable=False, index=True)
    booking_id = db.Column(
        db.Integer,
        db.ForeignKey("bookings.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    payment_method = db.Column(
        db.Enum("card", "upi", "cash", "netbanking", "wallet", name="payment_method_enum"),
        nullable=False,
    )
    payment_status = db.Column(
        db.Enum("pending", "paid", "failed", "refunded", name="payment_status_enum"),
        nullable=False,
        default="pending",
        index=True,
    )
    paid_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    booking = db.relationship("Booking", back_populates="payment")
    user = db.relationship("User", back_populates="payments")

    def to_dict(self, include_relations: bool = True) -> dict:
        """Serialize payment details."""
        data = {
            "id": self.id,
            "transaction_id": self.transaction_id,
            "booking_id": self.booking_id,
            "user_id": self.user_id,
            "amount": float(self.amount) if self.amount is not None else 0.0,
            "payment_method": self.payment_method,
            "payment_status": self.payment_status,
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
        return data
