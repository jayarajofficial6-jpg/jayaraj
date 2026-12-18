"""Parking zone management routes."""

from flask import Blueprint, g, request

from app.services import zone_service
from app.utils.decorators import admin_required
from app.utils.responses import success_response
from app.utils.validators import require_json_dict

zones_bp = Blueprint("zones", __name__, url_prefix="/api/zones")


@zones_bp.get("")
def list_zones():
    """List all parking zones."""
    zones = zone_service.list_zones()
    return success_response(
        data=[z.to_dict() for z in zones],
        message="Parking zones fetched successfully.",
        meta={"count": len(zones)},
    )


@zones_bp.post("")
@admin_required
def create_zone():
    """Create a new parking zone (Admin only)."""
    data = require_json_dict(request.get_json(silent=True))
    zone = zone_service.create_zone(data, actor=g.current_user)
    return success_response(
        data=zone.to_dict(),
        message="Parking zone created successfully.",
        status_code=201,
    )
