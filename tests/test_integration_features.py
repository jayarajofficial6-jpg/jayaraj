"""Tests for zones, tariffs, gate sessions, receipts, roles, and audit logs."""

from app.extensions import db
from app.models.user import User


def test_zones_tariffs_sessions_receipts_and_audit_logs(client, admin_headers, user_headers, app):
    u_headers = user_headers["headers"]

    # Create an attendant user via DB and log in
    with app.app_context():
        attendant = User(
            full_name="Gate Attendant",
            email="attendant@testparking.local",
            phone="9876500000",
            role="attendant",
            is_active=True,
        )
        attendant.set_password("AttendantPass!123")
        db.session.add(attendant)
        db.session.commit()

    att_login = client.post(
        "/api/auth/login",
        json={"email": "attendant@testparking.local", "password": "AttendantPass!123"},
    )
    assert att_login.status_code == 200
    assert att_login.get_json()["data"]["user"]["role"] == "attendant"
    att_headers = {"Authorization": f"Bearer {att_login.get_json()['data']['access_token']}"}

    # Admin creates a zone
    z_res = client.post(
        "/api/zones",
        headers=admin_headers,
        json={
            "code": "ZONE-A",
            "name": "Zone A - Main Gate",
            "location": "Admin Block",
            "capacity": 10,
        },
    )
    assert z_res.status_code == 201
    zone = z_res.get_json()["data"]

    # Admin creates an SUV slot in Zone A
    s_res = client.post(
        "/api/slots",
        headers=admin_headers,
        json={
            "zone_id": zone["id"],
            "slot_code": "A-105",
            "vehicle_type": "SUV",
            "hourly_rate": 30.00,
        },
    )
    assert s_res.status_code == 201
    slot = s_res.get_json()["data"]
    assert slot["vehicle_type"] == "suv"
    assert slot["zone_id"] == zone["id"]

    # Seed & list tariffs, update SUV tariff
    from app.services.tariff_service import ensure_default_tariffs

    with app.app_context():
        ensure_default_tariffs()

    t_list = client.get("/api/tariffs").get_json()["data"]
    assert len(t_list) == 5
    suv_tariff = next(t for t in t_list if t["vehicle_type"] == "suv")

    t_upd = client.put(
        f"/api/tariffs/{suv_tariff['id']}",
        headers=admin_headers,
        json={"base_charge": 50.00, "hourly_rate": 25.00, "grace_period_minutes": 10, "version": "v2.0"},
    )
    assert t_upd.status_code == 200
    assert t_upd.get_json()["data"]["base_charge"] == 50.0

    # Driver registers an SUV
    v_res = client.post(
        "/api/vehicles",
        headers=u_headers,
        json={"vehicle_number": "KA25CD5588", "vehicle_type": "SUV", "brand": "Mahindra", "model": "XUV700"},
    )
    assert v_res.status_code == 201
    vehicle = v_res.get_json()["data"]
    assert vehicle["vehicle_type"] == "suv"

    # Attendant records gate entry
    ent_res = client.post(
        "/api/sessions/entry",
        headers=att_headers,
        json={
            "registration_no": "KA25CD5588",
            "slot_id": slot["id"],
            "entry_time": "2026-12-18T10:00:00",
        },
    )
    assert ent_res.status_code == 201
    ses = ent_res.get_json()["data"]
    assert ses["status"] == "Active"

    # Vehicle now reports active session lock
    veh_check = client.get(f"/api/vehicles/{vehicle['id']}", headers=u_headers).get_json()["data"]
    assert veh_check["has_active_session"] is True

    # Attendant previews exit (2 hours -> 120m - 10m grace = 110m = 2 billable hrs => 50 + 2*25 = 100)
    prev_res = client.post(
        f"/api/sessions/{ses['session_code']}/exit-preview",
        headers=att_headers,
        json={"exit_time": "2026-12-18T12:00:00"},
    )
    assert prev_res.status_code == 200
    assert prev_res.get_json()["data"]["amount_due"] == 100.0

    # Attendant processes exit + payment
    exit_res = client.post(
        f"/api/sessions/{ses['session_code']}/exit",
        headers=att_headers,
        json={
            "exit_time": "2026-12-18T12:00:00",
            "payment_method": "UPI",
            "payment_status": "Successful",
        },
    )
    assert exit_res.status_code == 200
    exit_data = exit_res.get_json()["data"]
    assert exit_data["session"]["status"] == "Closed"
    receipt_no = exit_data["payment"]["receipt_no"]
    assert receipt_no.startswith("RCP-")

    # Driver can fetch receipt
    rec_res = client.get(f"/api/payments/receipt/{receipt_no}", headers=u_headers)
    assert rec_res.status_code == 200
    assert rec_res.get_json()["data"]["amount"] == 100.0

    # Attendant can mark slot maintenance and restore
    m_res = client.patch(
        f"/api/slots/{slot['id']}/status",
        headers=att_headers,
        json={"status": "Unavailable", "maintenance_note": "Cleaning"},
    )
    assert m_res.status_code == 200
    assert m_res.get_json()["data"]["status"] == "maintenance"

    # Admin updates user role and views audit logs
    role_res = client.patch(
        f"/api/admin/users/{user_headers['user']['id']}/role",
        headers=admin_headers,
        json={"role": "attendant"},
    )
    assert role_res.status_code == 200
    assert role_res.get_json()["data"]["role"] == "attendant"

    audit_res = client.get("/api/admin/audit-logs", headers=admin_headers)
    assert audit_res.status_code == 200
    assert audit_res.get_json()["meta"]["count"] >= 5
