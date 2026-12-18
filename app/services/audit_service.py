"""Audit logging helper service."""

import uuid

from app.extensions import db
from app.models.audit_log import AuditLog
from app.models.user import User


def record_audit_event(
    actor: User | None,
    action: str,
    target_id: str,
    reason: str = "",
) -> AuditLog:
    """Persist an audit log entry in the current database session."""
    role_labels = {
        "admin": "Administrator",
        "attendant": "Parking Attendant",
        "user": "Driver",
    }
    entry = AuditLog(
        event_code=f"AUD-{uuid.uuid4().hex[:8].upper()}",
        actor_id=actor.id if actor else None,
        actor_name=actor.full_name if actor else "System",
        actor_role=role_labels.get(actor.role, actor.role) if actor else "System",
        action=action,
        target_id=str(target_id)[:120],
        reason=(reason or "")[:255],
    )
    db.session.add(entry)
    return entry


def list_audit_logs(limit: int = 200) -> list[AuditLog]:
    """Return recent audit events newest-first."""
    return AuditLog.query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
