"""Payment management routes."""

from flask import Blueprint, g, request

from app.services import payment_service, session_service
from app.utils.decorators import admin_required, auth_required
from app.utils.errors import ValidationError
from app.utils.responses import success_response
from app.utils.validators import require_json_dict

payments_bp = Blueprint("payments", __name__, url_prefix="/api/payments")


@payments_bp.post("/calculate")
@auth_required
def calculate_fee():
    """Calculate parking fee for a booking or slot time window."""
    data = require_json_dict(request.get_json(silent=True))
    quote = payment_service.calculate_fee_quote(g.current_user, data)
    return success_response(data=quote, message="Parking fee calculated successfully.")


@payments_bp.post("")
@auth_required
def create_payment():
    """Process and store payment details for a booking."""
    data = require_json_dict(request.get_json(silent=True))
    payment = payment_service.process_payment(g.current_user, data)
    return success_response(
        data=payment.to_dict(),
        message="Payment recorded successfully.",
        status_code=201,
    )


@payments_bp.get("")
@auth_required
def list_payments():
    """Display payment history for the authenticated user (or all for admin)."""
    user_id_filter = None
    if request.args.get("user_id") is not None:
        try:
            user_id_filter = int(request.args["user_id"])
        except ValueError:
            raise ValidationError("Query parameter 'user_id' must be an integer.")

    payments = payment_service.list_payments(
        user=g.current_user,
        payment_status=request.args.get("payment_status"),
        user_id_filter=user_id_filter,
    )
    return success_response(
        data=[p.to_dict() for p in payments],
        message="Payment history fetched successfully.",
        meta={"count": len(payments)},
    )


@payments_bp.get("/<int:payment_id>")
@auth_required
def get_payment(payment_id: int):
    """Fetch a single payment record."""
    payment = payment_service.get_payment(g.current_user, payment_id)
    return success_response(data=payment.to_dict(), message="Payment fetched successfully.")


@payments_bp.get("/booking/<int:booking_id>")
@auth_required
def get_payment_by_booking(booking_id: int):
    """Fetch payment details for a specific booking."""
    payment = payment_service.get_payment_by_booking(g.current_user, booking_id)
    return success_response(data=payment.to_dict(), message="Payment fetched successfully.")


@payments_bp.get("/receipt/<receipt_no>")
@auth_required
def get_receipt(receipt_no: str):
    """Fetch a payment receipt by receipt number or session code."""
    payment = session_service.get_receipt(g.current_user, receipt_no)
    return success_response(data=payment.to_dict(), message="Receipt fetched successfully.")


@payments_bp.patch("/<int:payment_id>/status")
@admin_required
def update_payment_status(payment_id: int):
    """Update payment status (Admin only)."""
    data = require_json_dict(request.get_json(silent=True))
    payment = payment_service.update_payment_status(
        payment_id=payment_id,
        new_status=data.get("payment_status", ""),
    )
    return success_response(data=payment.to_dict(), message="Payment status updated successfully.")
