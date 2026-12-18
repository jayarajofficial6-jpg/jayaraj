"""Vehicle model."""

from datetime import datetime, timezone

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Vehicle(db.Model):
    """Customer vehicle registered for parking."""

    __tablename__ = "vehicles"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    vehicle_type = db.Column(
        db.Enum("two_wheeler", "four_wheeler", "ev", "heavy", name="vehicle_type_enum"),
        nullable=False,
    )
    brand = db.Column(db.String(80), nullable=True)
    model = db.Column(db.String(80), nullable=True)
    color = db.Column(db.String(40), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    owner = db.relationship("User", back_populates="vehicles")
    bookings = db.relationship(
        "Booking",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def to_dict(self) -> dict:
        """Serialize vehicle details."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "vehicle_number": self.vehicle_number,
            "vehicle_type": self.vehicle_type,
            "brand": self.brand,
            "model": self.model,
            "color": self.color,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
