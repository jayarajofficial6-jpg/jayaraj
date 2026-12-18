"""Pytest fixtures for testing the Vehicle Parking Management System backend."""

import os
import sys

import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.user import User  # noqa: E402


@pytest.fixture()
def app():
    """Create a fresh Flask application with an isolated database per test."""
    test_app = create_app("testing")
    with test_app.app_context():
        db.create_all()

    yield test_app

    with test_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Flask test client."""
    return app.test_client()


@pytest.fixture()
def admin_credentials(app):
    """Create an admin user directly in the test DB and return credentials."""
    email = "admin@testparking.local"
    password = "AdminTestPassword!123"
    with app.app_context():
        admin = User(
            full_name="Test Admin",
            email=email,
            phone="9876543210",
            role="admin",
            is_active=True,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
    return {"email": email, "password": password}


@pytest.fixture()
def admin_headers(client, admin_credentials):
    """Return Authorization headers for an authenticated admin."""
    res = client.post("/api/auth/admin/login", json=admin_credentials)
    assert res.status_code == 200
    token = res.get_json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def user_headers(client):
    """Register a standard user and return Authorization headers + user data."""
    payload = {
        "full_name": "Alice Driver",
        "email": "alice@example.com",
        "phone": "9123456789",
        "password": "UserPass123!",
    }
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 201
    data = res.get_json()["data"]
    return {
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "user": data["user"],
        "password": payload["password"],
    }


@pytest.fixture()
def second_user_headers(client):
    """Register a second standard user for isolation / authorization checks."""
    payload = {
        "full_name": "Bob Driver",
        "email": "bob@example.com",
        "phone": "9234567890",
        "password": "UserPass456!",
    }
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 201
    data = res.get_json()["data"]
    return {
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "user": data["user"],
    }
