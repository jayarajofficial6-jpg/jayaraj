"""Parking tariff routes."""

from flask import Blueprint, g, request

from app.services import tariff_service
from app.utils.decorators import admin_required
from app.utils.responses import success_response
from app.utils.validators import require_json_dict

tariffs_bp = Blueprint("tariffs", __name__, url_prefix="/api/tariffs")


@tariffs_bp.get("")
def list_tariffs():
    """List active and configured parking tariffs."""
    tariffs = tariff_service.list_tariffs()
    return success_response(
        data=[t.to_dict() for t in tariffs],
        message="Tariffs fetched successfully.",
        meta={"count": len(tariffs)},
    )


@tariffs_bp.put("/<int:tariff_id>")
@admin_required
def update_tariff(tariff_id: int):
    """Update a tariff configuration (Admin only)."""
    data = require_json_dict(request.get_json(silent=True))
    tariff = tariff_service.update_tariff(tariff_id, data, actor=g.current_user)
    return success_response(
        data=tariff.to_dict(),
        message="Tariff updated successfully.",
    )
