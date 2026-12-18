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
        db.Enum("two_wheeler", "four_wheeler", "suv", "ev", "heavy", name="vehicle_type_enum"),
        nullable=False,
    )
    brand = db.Column(db.String(80), nullable=True)
    model = db.Column(db.String(80), nullable=True)
    color = db.Column(db.String(40), nullable=True)
    notes = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    owner = db.relationship("User", back_populates="vehicles")
    bookings = db.relationship(
        "Booking",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        lazy="select",
    )
    sessions = db.relationship(
        "ParkingSession",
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
            "notes": self.notes,
            "owner_name": self.owner.full_name if self.owner else None,
            "owner_phone": self.owner.phone if self.owner else None,
            "has_active_session": any(s.status == "Active" for s in self.sessions) if self.sessions else False,
            "active_session_id": next((s.session_code for s in self.sessions if s.status == "Active"), None) if self.sessions else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
