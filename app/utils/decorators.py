"""Authentication and role-based access control decorators."""

from functools import wraps

from flask import g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extensions import db
from app.models.user import User
from app.utils.errors import ForbiddenError, UnauthorizedError


def _load_current_user() -> User:
    raw_id = get_jwt_identity()
    try:
        user_id = int(raw_id)
    except (TypeError, ValueError):
        raise UnauthorizedError("Invalid authentication token identity.")

    user = db.session.get(User, user_id)
    if not user:
        raise UnauthorizedError("Authenticated user no longer exists.")
    if not user.is_active:
        raise ForbiddenError("User account is deactivated.")
    return user


def auth_required(fn):
    """Verify JWT and attach the active User to flask.g.current_user."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        g.current_user = _load_current_user()
        return fn(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles: str):
    """Verify JWT and enforce that the current user holds one of allowed_roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = _load_current_user()
            if user.role not in allowed_roles:
                raise ForbiddenError("You do not have permission to perform this action.")
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator


admin_required = role_required("admin")
staff_required = role_required("attendant", "admin")
