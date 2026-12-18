"""Audit log model."""

from datetime import datetime, timezone

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditLog(db.Model):
    """Immutable audit trail for admin and attendant actions."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    event_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    actor_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_name = db.Column(db.String(120), nullable=False, default="System")
    actor_role = db.Column(db.String(40), nullable=False, default="System")
    action = db.Column(db.String(80), nullable=False, index=True)
    target_id = db.Column(db.String(120), nullable=False, default="")
    reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "event_code": self.event_code,
            "actor_id": self.actor_id,
            "actor": self.actor_name,
            "actor_role": self.actor_role,
            "action": self.action,
            "target_id": self.target_id,
            "reason": self.reason or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
