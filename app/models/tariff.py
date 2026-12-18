"""Parking tariff configuration model."""

from datetime import datetime, timezone
from decimal import Decimal

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Tariff(db.Model):
    """Pricing rule per vehicle category."""

    __tablename__ = "tariffs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vehicle_type = db.Column(
        db.Enum("two_wheeler", "four_wheeler", "suv", "ev", "heavy", name="tariff_vehicle_type_enum"),
        unique=True,
        nullable=False,
    )
    base_charge = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("20.00"))
    hourly_rate = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("20.00"))
    grace_period_minutes = db.Column(db.Integer, nullable=False, default=10)
    version = db.Column(db.String(30), nullable=False, default="v1.0")
    status = db.Column(db.String(20), nullable=False, default="Active")
    effective_from = db.Column(db.String(20), nullable=False, default="2026-10-01")
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "vehicle_type": self.vehicle_type,
            "base_charge": float(self.base_charge) if self.base_charge is not None else 0.0,
            "hourly_rate": float(self.hourly_rate) if self.hourly_rate is not None else 0.0,
            "grace_period_minutes": self.grace_period_minutes,
            "version": self.version,
            "status": self.status,
            "effective_from": self.effective_from,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
