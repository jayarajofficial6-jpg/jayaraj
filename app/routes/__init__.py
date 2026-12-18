"""Blueprint registration."""

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Register all REST API blueprints on the Flask application."""
    from app.routes.admin_routes import admin_bp
    from app.routes.auth_routes import auth_bp
    from app.routes.booking_routes import bookings_bp
    from app.routes.health_routes import health_bp
    from app.routes.payment_routes import payments_bp
    from app.routes.session_routes import sessions_bp
    from app.routes.slot_routes import slots_bp
    from app.routes.tariff_routes import tariffs_bp
    from app.routes.vehicle_routes import vehicles_bp
    from app.routes.zone_routes import zones_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(vehicles_bp)
    app.register_blueprint(zones_bp)
    app.register_blueprint(slots_bp)
    app.register_blueprint(tariffs_bp)
    app.register_blueprint(bookings_bp)
    app.register_blueprint(sessions_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(admin_bp)
