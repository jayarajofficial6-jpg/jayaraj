"""Booking lifecycle, double-booking prevention, and payment workflow tests."""

from datetime import datetime, timedelta, timezone


def _iso_future(hours_ahead: int) -> str:
    dt = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) + timedelta(hours=hours_ahead)
    return dt.isoformat()


def test_booking_double_booking_approval_cancellation_and_payments(
    client, admin_headers, user_headers, second_user_headers
):
    u1_headers = user_headers["headers"]
    u2_headers = second_user_headers["headers"]

    # Create car slot & bike slot
    car_slot = client.post(
        "/api/slots",
        headers=admin_headers,
        json={"slot_code": "C-101", "vehicle_type": "four_wheeler", "hourly_rate": 50.00},
    ).get_json()["data"]

    bike_slot = client.post(
        "/api/slots",
        headers=admin_headers,
        json={"slot_code": "M-101", "vehicle_type": "two_wheeler", "hourly_rate": 20.00},
    ).get_json()["data"]

    # Register vehicles for user 1 & user 2
    v1 = client.post(
        "/api/vehicles",
        headers=u1_headers,
        json={"vehicle_number": "MH12DE1433", "vehicle_type": "four_wheeler"},
    ).get_json()["data"]

    v2 = client.post(
        "/api/vehicles",
        headers=u2_headers,
        json={"vehicle_number": "MH14XY9999", "vehicle_type": "four_wheeler"},
    ).get_json()["data"]

    start_1 = _iso_future(1)
    end_1 = _iso_future(4)  # 3 hours -> 3 * 50 = 150.00

    # Vehicle type mismatch rejected
    mismatch = client.post(
        "/api/bookings",
        headers=u1_headers,
        json={
            "vehicle_id": v1["id"],
            "slot_id": bike_slot["id"],
            "start_time": start_1,
            "end_time": end_1,
        },
    )
    assert mismatch.status_code == 400

    # Check availability before booking
    chk = client.post(
        "/api/bookings/check-availability",
        headers=u1_headers,
        json={"slot_id": car_slot["id"], "start_time": start_1, "end_time": end_1},
    )
    assert chk.status_code == 200
    assert chk.get_json()["data"]["available"] is True
    assert chk.get_json()["data"]["estimated_amount"] == 150.0

    # User 1 books car_slot
    b1_res = client.post(
        "/api/bookings",
        headers=u1_headers,
        json={
            "vehicle_id": v1["id"],
            "slot_id": car_slot["id"],
            "start_time": start_1,
            "end_time": end_1,
            "notes": "Near elevator",
        },
    )
    assert b1_res.status_code == 201
    b1 = b1_res.get_json()["data"]
    assert b1["booking_code"].startswith("PKG-")
    assert b1["status"] == "pending"
    assert b1["estimated_amount"] == 150.0

    # Double booking on overlapping window rejected
    overlap_res = client.post(
        "/api/bookings",
        headers=u2_headers,
        json={
            "vehicle_id": v2["id"],
            "slot_id": car_slot["id"],
            "start_time": _iso_future(2),
            "end_time": _iso_future(5),
        },
    )
    assert overlap_res.status_code == 409

    # Vehicle cannot be deleted while booking is pending
    del_v1 = client.delete(f"/api/vehicles/{v1['id']}", headers=u1_headers)
    assert del_v1.status_code == 409

    # Admin approves booking
    app_res = client.patch(
        f"/api/bookings/{b1['id']}/approve",
        headers=admin_headers,
        json={"admin_remarks": "Confirmed"},
    )
    assert app_res.status_code == 200
    assert app_res.get_json()["data"]["status"] == "approved"

    # Calculate fee endpoint
    calc_res = client.post(
        "/api/payments/calculate",
        headers=u1_headers,
        json={"booking_id": b1["id"]},
    )
    assert calc_res.status_code == 200
    assert calc_res.get_json()["data"]["amount"] == 150.0

    # Failed payment attempt followed by successful retry
    fail_pay = client.post(
        "/api/payments",
        headers=u1_headers,
        json={"booking_id": b1["id"], "payment_method": "upi", "payment_status": "failed"},
    )
    assert fail_pay.status_code == 201
    assert fail_pay.get_json()["data"]["payment_status"] == "failed"

    ok_pay = client.post(
        "/api/payments",
        headers=u1_headers,
        json={"booking_id": b1["id"], "payment_method": "upi", "payment_status": "paid"},
    )
    assert ok_pay.status_code == 201
    payment = ok_pay.get_json()["data"]
    assert payment["payment_status"] == "paid"
    assert payment["amount"] == 150.0
    assert payment["transaction_id"].startswith("TXN-")

    # Duplicate payment rejected
    dup_pay = client.post(
        "/api/payments",
        headers=u1_headers,
        json={"booking_id": b1["id"], "payment_method": "card"},
    )
    assert dup_pay.status_code == 409

    # Payment history visible to user 1
    hist_res = client.get("/api/payments", headers=u1_headers)
    assert hist_res.status_code == 200
    assert hist_res.get_json()["meta"]["count"] == 1

    # User 1 cancels approved & paid booking -> payment marked refunded
    cancel_res = client.patch(
        f"/api/bookings/{b1['id']}/cancel",
        headers=u1_headers,
        json={"reason": "Change of plans"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.get_json()["data"]["status"] == "cancelled"
    assert cancel_res.get_json()["data"]["payment_status"] == "refunded"

    # Now user 2 can book the freed window
    b2_res = client.post(
        "/api/bookings",
        headers=u2_headers,
        json={
            "vehicle_id": v2["id"],
            "slot_id": car_slot["id"],
            "start_time": start_1,
            "end_time": end_1,
        },
    )
    assert b2_res.status_code == 201
    b2 = b2_res.get_json()["data"]

    # Admin rejects b2
    rej_res = client.patch(
        f"/api/bookings/{b2['id']}/reject",
        headers=admin_headers,
        json={"admin_remarks": "VIP reservation"},
    )
    assert rej_res.status_code == 200
    assert rej_res.get_json()["data"]["status"] == "rejected"
