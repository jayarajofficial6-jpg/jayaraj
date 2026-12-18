"""Authentication and user profile service."""

from datetime import datetime, timezone

from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models.token_blocklist import TokenBlocklist
from app.models.user import User
from app.utils.errors import ConflictError, ForbiddenError, UnauthorizedError, ValidationError
from app.utils.validators import (
    require_non_empty_str,
    validate_email,
    validate_password,
    validate_phone,
)


def _issue_access_token(user: User) -> str:
    return create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "email": user.email},
    )


def register_user(data: dict) -> dict:
    """Register a new standard user account and issue a JWT token."""
    full_name = require_non_empty_str(data, "full_name", max_length=120)
    email = validate_email(data.get("email", ""))
    phone = validate_phone(data.get("phone", ""))
    password = validate_password(data.get("password", ""))

    if User.query.filter_by(email=email).first():
        raise ConflictError("An account with this email already exists.")

    user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        role="user",
        is_active=True,
    )
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    return {
        "user": user.to_dict(),
        "access_token": _issue_access_token(user),
        "token_type": "Bearer",
    }


def login_user(data: dict, admin_only: bool = False) -> dict:
    """Authenticate a user or admin and issue a JWT access token."""
    email = validate_email(data.get("email", ""))
    password = data.get("password")
    if not isinstance(password, str) or not password:
        raise ValidationError("Password is required.")

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        raise UnauthorizedError("Invalid email or password.")

    if not user.is_active:
        raise ForbiddenError("Your account has been deactivated. Contact an administrator.")

    if admin_only and user.role != "admin":
        raise ForbiddenError("Administrator privileges are required for this login.")

    return {
        "user": user.to_dict(),
        "access_token": _issue_access_token(user),
        "token_type": "Bearer",
    }


def logout_token(jwt_payload: dict, user_id: int) -> None:
    """Revoke the current JWT by recording its JTI in the blocklist."""
    jti = jwt_payload.get("jti")
    if not jti:
        raise ValidationError("Invalid token payload.")

    existing = TokenBlocklist.query.filter_by(jti=jti).first()
    if existing:
        return

    exp_ts = jwt_payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=timezone.utc).replace(tzinfo=None)
        if exp_ts
        else None
    )

    entry = TokenBlocklist(
        jti=jti,
        token_type=jwt_payload.get("type", "access"),
        user_id=user_id,
        expires_at=expires_at,
    )
    db.session.add(entry)
    db.session.commit()


def update_profile(user: User, data: dict) -> User:
    """Update the authenticated user's profile fields."""
    updated = False
    if "full_name" in data:
        user.full_name = require_non_empty_str(data, "full_name", max_length=120)
        updated = True
    if "phone" in data:
        user.phone = validate_phone(data.get("phone", ""))
        updated = True

    if not updated:
        raise ValidationError("Provide at least one field to update: full_name or phone.")

    db.session.commit()
    return user


def change_password(user: User, data: dict) -> None:
    """Verify current password and update to a new password."""
    current_password = data.get("current_password")
    if not isinstance(current_password, str) or not current_password:
        raise ValidationError("Field 'current_password' is required.")

    if not user.check_password(current_password):
        raise UnauthorizedError("Current password is incorrect.")

    new_password = validate_password(data.get("new_password", ""))
    user.set_password(new_password)
    db.session.commit()


def request_password_recovery(raw_email: str) -> str:
    """Validate email and return a non-enumerating recovery message."""
    email = validate_email(raw_email)
    return f"If an account exists for {email}, password recovery instructions have been recorded. Contact the campus administrator for a reset."
