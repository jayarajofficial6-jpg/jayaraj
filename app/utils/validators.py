"""Input validation and normalization helpers."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re

from app.utils.errors import ValidationError

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")
# Normalized plate: 4-15 uppercase alphanumeric chars with at least one letter and one digit.
VEHICLE_NUMBER_RE = re.compile(r"^(?=.*[A-Z])(?=.*\d)[A-Z0-9]{4,15}$")

VEHICLE_TYPE_ALIASES = {
    "two_wheeler": "two_wheeler",
    "2w": "two_wheeler",
    "bike": "two_wheeler",
    "motorcycle": "two_wheeler",
    "scooter": "two_wheeler",
    "four_wheeler": "four_wheeler",
    "4w": "four_wheeler",
    "car": "four_wheeler",
    "sedan": "four_wheeler",
    "hatchback": "four_wheeler",
    "suv": "suv",
    "ev": "ev",
    "electric": "ev",
    "electric_vehicle": "ev",
    "heavy": "heavy",
    "truck": "heavy",
    "bus": "heavy",
    "van": "heavy",
}

SLOT_STATUSES = {"available", "occupied", "reserved", "maintenance"}
SLOT_STATUS_ALIASES = {
    "available": "available",
    "occupied": "occupied",
    "reserved": "reserved",
    "maintenance": "maintenance",
    "unavailable": "maintenance",
}
PAYMENT_METHODS = {"card", "upi", "cash", "netbanking", "wallet"}
PAYMENT_STATUSES = {"pending", "paid", "failed", "refunded"}


def require_json_dict(payload) -> dict:
    """Ensure the request body is a JSON object."""
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    return payload


def require_non_empty_str(data: dict, field: str, max_length: int = 255) -> str:
    """Validate and return a trimmed non-empty string field."""
    val = data.get(field)
    if not isinstance(val, str) or not val.strip():
        raise ValidationError(f"Field '{field}' is required and must be a non-empty string.")
    cleaned = val.strip()
    if len(cleaned) > max_length:
        raise ValidationError(f"Field '{field}' must be at most {max_length} characters.")
    return cleaned


def optional_str(data: dict, field: str, max_length: int = 255) -> str | None:
    """Validate an optional string field if present."""
    if field not in data or data[field] is None:
        return None
    val = data[field]
    if not isinstance(val, str):
        raise ValidationError(f"Field '{field}' must be a string.")
    cleaned = val.strip()
    if len(cleaned) > max_length:
        raise ValidationError(f"Field '{field}' must be at most {max_length} characters.")
    return cleaned or None


def validate_email(raw_email: str) -> str:
    """Normalize and validate an email address."""
    if not isinstance(raw_email, str) or not raw_email.strip():
        raise ValidationError("Email is required.")
    email = raw_email.strip().lower()
    if len(email) > 150 or not EMAIL_RE.match(email):
        raise ValidationError("Invalid email format.")
    return email


def validate_phone(raw_phone: str) -> str:
    """Normalize and validate a phone number (10-15 digits, optional leading +)."""
    if not isinstance(raw_phone, str) or not raw_phone.strip():
        raise ValidationError("Phone number is required.")
    cleaned = re.sub(r"[\s()-]+", "", raw_phone.strip())
    if not PHONE_RE.match(cleaned):
        raise ValidationError("Invalid phone number. Expected 10 to 15 digits.")
    return cleaned


def validate_password(password: str, min_length: int = 6) -> str:
    """Validate password strength."""
    if not isinstance(password, str) or len(password) < min_length:
        raise ValidationError(f"Password must be at least {min_length} characters long.")
    if len(password) > 128:
        raise ValidationError("Password must be at most 128 characters long.")
    return password


def validate_vehicle_number(raw_number: str) -> str:
    """Normalize (strip spaces/hyphens, uppercase) and validate a vehicle registration number."""
    if not isinstance(raw_number, str) or not raw_number.strip():
        raise ValidationError("Vehicle number is required.")
    normalized = re.sub(r"[\s-]+", "", raw_number.strip().upper())
    if not VEHICLE_NUMBER_RE.match(normalized):
        raise ValidationError(
            "Invalid vehicle number. Use 4-15 alphanumeric characters containing both letters and numbers (e.g., KA01AB1234)."
        )
    return normalized


def normalize_vehicle_type(raw_type: str) -> str:
    """Normalize vehicle type labels into canonical DB enum values."""
    if not isinstance(raw_type, str) or not raw_type.strip():
        raise ValidationError("Vehicle type is required.")
    key = re.sub(r"[\s-]+", "_", raw_type.strip().lower())
    canonical = VEHICLE_TYPE_ALIASES.get(key)
    if not canonical:
        raise ValidationError(
            "Invalid vehicle_type. Supported values: two_wheeler, four_wheeler, ev, heavy (aliases: bike, car, suv, electric, truck)."
        )
    return canonical


def validate_slot_status(raw_status: str) -> str:
    """Validate parking slot status."""
    if not isinstance(raw_status, str) or not raw_status.strip():
        raise ValidationError("Slot status is required.")
    status = SLOT_STATUS_ALIASES.get(raw_status.strip().lower())
    if not status or status not in SLOT_STATUSES:
        raise ValidationError("Invalid status. Allowed values: available, occupied, reserved, maintenance.")
    return status


def validate_decimal_amount(value, field: str = "amount", allow_zero: bool = False) -> Decimal:
    """Parse and validate a non-negative (or strictly positive) currency amount."""
    if value is None or isinstance(value, bool):
        raise ValidationError(f"Field '{field}' is required.")
    try:
        dec = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValidationError(f"Field '{field}' must be a valid number.")
    if allow_zero:
        if dec < Decimal("0.00"):
            raise ValidationError(f"Field '{field}' cannot be negative.")
    else:
        if dec <= Decimal("0.00"):
            raise ValidationError(f"Field '{field}' must be greater than zero.")
    return dec


def parse_datetime(value, field: str = "datetime") -> datetime:
    """Parse an ISO-8601 datetime string into naive UTC datetime."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"Field '{field}' is required as an ISO datetime string.")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        raise ValidationError(
            f"Invalid '{field}' format. Use ISO-8601 (e.g., 2026-12-20T10:00:00)."
        )
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def validate_payment_method(raw_method: str) -> str:
    """Validate payment method."""
    if not isinstance(raw_method, str) or not raw_method.strip():
        raise ValidationError("Payment method is required.")
    method = raw_method.strip().lower()
    if method not in PAYMENT_METHODS:
        raise ValidationError(
            f"Invalid payment_method. Allowed values: {', '.join(sorted(PAYMENT_METHODS))}."
        )
    return method


def validate_payment_status(raw_status: str) -> str:
    """Validate payment status."""
    if not isinstance(raw_status, str) or not raw_status.strip():
        raise ValidationError("Payment status is required.")
    status = raw_status.strip().lower()
    if status not in PAYMENT_STATUSES:
        raise ValidationError(
            f"Invalid payment_status. Allowed values: {', '.join(sorted(PAYMENT_STATUSES))}."
        )
    return status
