"""Parking slot CRUD, authorization, and availability tests."""


def test_slot_management_and_authorization(client, admin_headers, user_headers):
    # Non-admin cannot create slots
    forbidden = client.post(
        "/api/slots",
        headers=user_headers["headers"],
        json={"slot_code": "A-101", "vehicle_type": "two_wheeler", "hourly_rate": 15},
    )
    assert forbidden.status_code == 403

    # Admin creates slots
    s1 = client.post(
        "/api/slots",
        headers=admin_headers,
        json={
            "slot_code": "a-101",
            "floor": "Ground",
            "zone": "A",
            "vehicle_type": "two_wheeler",
            "hourly_rate": 15.00,
        },
    )
    assert s1.status_code == 201
    slot1 = s1.get_json()["data"]
    assert slot1["slot_code"] == "A-101"

    s2 = client.post(
        "/api/slots",
        headers=admin_headers,
        json={
            "slot_code": "B-201",
            "floor": "First",
            "zone": "B",
            "vehicle_type": "four_wheeler",
            "hourly_rate": 40.00,
            "status": "occupied",
        },
    )
    assert s2.status_code == 201

    # Filter available slots
    avail_res = client.get("/api/slots?status=available")
    assert avail_res.status_code == 200
    assert avail_res.get_json()["meta"]["count"] == 1

    # Availability summary by vehicle type
    summary_res = client.get("/api/slots/availability")
    assert summary_res.status_code == 200
    summary = summary_res.get_json()["data"]
    assert summary["total_slots"] == 2
    assert summary["available_slots"] == 1
    assert summary["occupied_slots"] == 1
    assert summary["by_vehicle_type"]["two_wheeler"]["available"] == 1
    assert summary["by_vehicle_type"]["four_wheeler"]["occupied"] == 1

    # Update slot
    upd_res = client.put(
        f"/api/slots/{slot1['id']}",
        headers=admin_headers,
        json={"hourly_rate": 20.00, "status": "maintenance"},
    )
    assert upd_res.status_code == 200
    assert upd_res.get_json()["data"]["hourly_rate"] == 20.0
    assert upd_res.get_json()["data"]["status"] == "maintenance"

    # Delete slot
    del_res = client.delete(f"/api/slots/{slot1['id']}", headers=admin_headers)
    assert del_res.status_code == 200
