"""Admin dashboard metrics and user management tests."""

from datetime import datetime, timedelta, timezone


def _iso_rel(hours_offset: int) -> str:
    dt = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) + timedelta(hours=hours_offset)
    return dt.isoformat()


def test_admin_dashboard_summary_and_user_status(client, admin_headers, user_headers):
    u_headers = user_headers["headers"]
    user_id = user_headers["user"]["id"]

    # Non-admin denied
    denied = client.get("/api/admin/dashboard", headers=u_headers)
    assert denied.status_code == 403

    # Seed slot, vehicle, booking (active right now), approval, and payment
    slot = client.post(
        "/api/slots",
        headers=admin_headers,
        json={"slot_code": "D-101", "vehicle_type": "ev", "hourly_rate": 60.00},
    ).get_json()["data"]

    client.post(
        "/api/slots",
        headers=admin_headers,
        json={"slot_code": "D-102", "vehicle_type": "ev", "hourly_rate": 60.00},
    )

    vehicle = client.post(
        "/api/vehicles",
        headers=u_headers,
        json={"vehicle_number": "KA05EV1010", "vehicle_type": "ev"},
    ).get_json()["data"]

    booking = client.post(
        "/api/bookings",
        headers=u_headers,
        json={
            "vehicle_id": vehicle["id"],
            "slot_id": slot["id"],
            "start_time": _iso_rel(-1),
            "end_time": _iso_rel(1),
        },
    ).get_json()["data"]

    # Approve currently-active booking -> slot D-101 becomes occupied
    app_res = client.patch(f"/api/bookings/{booking['id']}/approve", headers=admin_headers)
    assert app_res.status_code == 200

    # Pay for booking (2 hours * 60 = 120)
    pay_res = client.post(
        "/api/payments",
        headers=u_headers,
        json={"booking_id": booking["id"], "payment_method": "card"},
    )
    assert pay_res.status_code == 201

    # Check admin dashboard metrics
    dash_res = client.get("/api/admin/dashboard", headers=admin_headers)
    assert dash_res.status_code == 200
    dash = dash_res.get_json()["data"]

    assert dash["users"]["total_registered_users"] == 1
    assert dash["vehicles"]["total_vehicles"] == 1
    assert dash["parking_slots"]["total_slots"] == 2
    assert dash["parking_slots"]["occupied_slots"] == 1
    assert dash["parking_slots"]["available_slots"] == 1
    assert dash["bookings"]["total_bookings"] == 1
    assert dash["bookings"]["approved_bookings"] == 1
    assert dash["bookings"]["pending_requests"] == 0
    assert dash["revenue_summary"]["total_revenue"] == 120.0
    assert dash["revenue_summary"]["paid_transactions"] == 1

    # Complete booking -> releases slot back to available
    comp_res = client.patch(f"/api/bookings/{booking['id']}/complete", headers=u_headers)
    assert comp_res.status_code == 200
    assert comp_res.get_json()["data"]["status"] == "completed"

    slot_after = client.get(f"/api/slots/{slot['id']}").get_json()["data"]
    assert slot_after["status"] == "available"

    # Admin lists users and deactivates user
    users_res = client.get("/api/admin/users?role=user", headers=admin_headers)
    assert users_res.status_code == 200
    assert users_res.get_json()["meta"]["count"] == 1

    deact = client.patch(
        f"/api/admin/users/{user_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.get_json()["data"]["is_active"] is False

    # Deactivated user token is blocked
    blocked = client.get("/api/auth/me", headers=u_headers)
    assert blocked.status_code == 403
