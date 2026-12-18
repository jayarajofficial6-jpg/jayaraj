"""Vehicle management routes."""

from flask import Blueprint, g, request

from app.services import vehicle_service
from app.utils.decorators import auth_required
from app.utils.errors import ValidationError
from app.utils.responses import success_response
from app.utils.validators import require_json_dict

vehicles_bp = Blueprint("vehicles", __name__, url_prefix="/api/vehicles")


@vehicles_bp.post("")
@auth_required
def create_vehicle():
    """Register a new vehicle."""
    data = require_json_dict(request.get_json(silent=True))
    vehicle = vehicle_service.add_vehicle(g.current_user, data)
    return success_response(
        data=vehicle.to_dict(),
        message="Vehicle registered successfully.",
        status_code=201,
    )


@vehicles_bp.get("")
@auth_required
def list_vehicles():
    """List registered vehicles for current user (or all for admin)."""
    raw_user_id = request.args.get("user_id")
    user_id_filter = None
    if raw_user_id is not None:
        try:
            user_id_filter = int(raw_user_id)
        except ValueError:
            raise ValidationError("Query parameter 'user_id' must be an integer.")

    vehicles = vehicle_service.list_vehicles(
        user=g.current_user,
        user_id_filter=user_id_filter,
        vehicle_type=request.args.get("vehicle_type"),
        search=request.args.get("search"),
    )
    return success_response(
        data=[v.to_dict() for v in vehicles],
        message="Vehicles fetched successfully.",
        meta={"count": len(vehicles)},
    )


@vehicles_bp.get("/<int:vehicle_id>")
@auth_required
def get_vehicle(vehicle_id: int):
    """Get a single vehicle."""
    vehicle = vehicle_service.get_vehicle(g.current_user, vehicle_id)
    return success_response(data=vehicle.to_dict(), message="Vehicle fetched successfully.")


@vehicles_bp.put("/<int:vehicle_id>")
@auth_required
def update_vehicle(vehicle_id: int):
    """Update a registered vehicle."""
    data = require_json_dict(request.get_json(silent=True))
    vehicle = vehicle_service.update_vehicle(g.current_user, vehicle_id, data)
    return success_response(data=vehicle.to_dict(), message="Vehicle updated successfully.")


@vehicles_bp.delete("/<int:vehicle_id>")
@auth_required
def delete_vehicle(vehicle_id: int):
    """Delete a registered vehicle."""
    vehicle_service.delete_vehicle(g.current_user, vehicle_id)
    return success_response(message="Vehicle deleted successfully.")
