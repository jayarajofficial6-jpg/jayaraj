"""Flask application factory and extension initialization."""

import os

from dotenv import load_dotenv
from flask import Flask

# Load environment variables before importing config_by_name so DB_* vars are evaluated.
load_dotenv()

from app.config import config_by_name  # noqa: E402
from app.extensions import cors, db, jwt  # noqa: E402
from app.routes import register_blueprints  # noqa: E402
from app.utils.errors import register_error_handlers  # noqa: E402
from app.utils.responses import error_response  # noqa: E402


def _register_jwt_callbacks() -> None:
    """Attach JWT blocklist and standardized JSON error callbacks."""
    from app.models.token_blocklist import TokenBlocklist

    @jwt.token_in_blocklist_loader
    def is_token_revoked(_jwt_header, jwt_payload) -> bool:
        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return db.session.query(TokenBlocklist.id).filter_by(jti=jti).first() is not None

    @jwt.revoked_token_loader
    def revoked_token_callback(_jwt_header, _jwt_payload):
        return error_response(
            message="Token has been revoked. Please log in again.",
            status_code=401,
            error_code="TOKEN_REVOKED",
        )

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return error_response(
            message="Authentication token has expired. Please log in again.",
            status_code=401,
            error_code="TOKEN_EXPIRED",
        )

    @jwt.invalid_token_loader
    def invalid_token_callback(reason: str):
        return error_response(
            message=f"Invalid authentication token: {reason}",
            status_code=401,
            error_code="INVALID_TOKEN",
        )

    @jwt.unauthorized_loader
    def missing_token_callback(reason: str):
        return error_response(
            message=f"Authorization token is required: {reason}",
            status_code=401,
            error_code="AUTHORIZATION_REQUIRED",
        )


def _register_cli_commands(app: Flask) -> None:
    """Register Flask CLI commands for DB setup and admin seeding."""
    import click
    from app.models.slot import ParkingSlot
    from app.models.user import User

    @app.cli.command("init-db")
    def init_db_command():
        """Create all database tables defined by SQLAlchemy models."""
        db.create_all()
        click.echo("Database tables initialized successfully.")

    @app.cli.command("seed-admin")
    def seed_admin_command():
        """Create an administrator account using ADMIN_* environment variables."""
        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")
        full_name = os.getenv("ADMIN_NAME", "System Admin").strip()
        phone = os.getenv("ADMIN_PHONE", "9999999999").strip()

        if not email or not password:
            raise click.ClickException(
                "ADMIN_EMAIL and ADMIN_PASSWORD environment variables must be set."
            )

        existing = User.query.filter_by(email=email).first()
        if existing:
            click.echo(f"Admin account '{email}' already exists (id={existing.id}).")
            return

        admin = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role="admin",
            is_active=True,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Admin account '{email}' created successfully (id={admin.id}).")

    @app.cli.command("seed-slots")
    def seed_slots_command():
        """Seed initial zones, tariffs, and parking slots if empty."""
        from app.models.zone import ParkingZone
        from app.services.tariff_service import ensure_default_tariffs

        ensure_default_tariffs()

        if ParkingZone.query.count() == 0:
            z1 = ParkingZone(code="ZONE-A", name="Zone A - Main Campus Gate", location="Near Admin Block & Central Library", capacity=8, status="Active")
            z2 = ParkingZone(code="ZONE-B", name="Zone B - Engineering Block", location="Behind School of Computer Science", capacity=6, status="Active")
            z3 = ParkingZone(code="ZONE-C", name="Zone C - EV & Visitor Bay", location="East Gate Charging Pavilion", capacity=4, status="Active")
            db.session.add_all([z1, z2, z3])
            db.session.commit()
        else:
            z1 = ParkingZone.query.filter_by(code="ZONE-A").first() or ParkingZone.query.first()
            z2 = ParkingZone.query.filter_by(code="ZONE-B").first() or z1
            z3 = ParkingZone.query.filter_by(code="ZONE-C").first() or z1

        if ParkingSlot.query.count() > 0:
            click.echo("Parking slots already exist; skipping slot seed.")
            return

        samples = [
            ParkingSlot(slot_code="A-101", floor="Ground", zone=z1.name, zone_id=z1.id, vehicle_type="four_wheeler", hourly_rate=20.00),
            ParkingSlot(slot_code="A-102", floor="Ground", zone=z1.name, zone_id=z1.id, vehicle_type="four_wheeler", hourly_rate=20.00),
            ParkingSlot(slot_code="A-103", floor="Ground", zone=z1.name, zone_id=z1.id, vehicle_type="suv", hourly_rate=30.00),
            ParkingSlot(slot_code="A-104", floor="Ground", zone=z1.name, zone_id=z1.id, vehicle_type="two_wheeler", hourly_rate=10.00),
            ParkingSlot(slot_code="B-201", floor="First", zone=z2.name, zone_id=z2.id, vehicle_type="four_wheeler", hourly_rate=20.00),
            ParkingSlot(slot_code="B-202", floor="First", zone=z2.name, zone_id=z2.id, vehicle_type="suv", hourly_rate=30.00),
            ParkingSlot(slot_code="B-203", floor="First", zone=z2.name, zone_id=z2.id, vehicle_type="two_wheeler", hourly_rate=10.00),
            ParkingSlot(slot_code="C-301", floor="Ground", zone=z3.name, zone_id=z3.id, vehicle_type="ev", hourly_rate=20.00),
            ParkingSlot(slot_code="C-302", floor="Ground", zone=z3.name, zone_id=z3.id, vehicle_type="ev", hourly_rate=20.00),
        ]
        db.session.add_all(samples)
        db.session.commit()
        click.echo(f"Seeded {len(samples)} sample parking slots across zones.")


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    env_name = config_name or os.getenv("FLASK_ENV", "development")
    cfg_class = config_by_name.get(env_name, config_by_name["development"])

    app = Flask(__name__)
    app.config.from_object(cfg_class)

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"],
                "allow_headers": ["Content-Type", "Authorization"],
                "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            }
        },
        supports_credentials=True,
    )

    # Import models so SQLAlchemy metadata is populated before create_all().
    from app import models  # noqa: F401

    _register_jwt_callbacks()
    register_error_handlers(app)
    register_blueprints(app)
    _register_cli_commands(app)

    return app
