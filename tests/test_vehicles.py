"""Vehicle CRUD and validation tests."""


def test_vehicle_crud_and_validation(client, user_headers, second_user_headers):
    headers = user_headers["headers"]
    other_headers = second_user_headers["headers"]

    # Invalid vehicle number rejected
    bad_res = client.post(
        "/api/vehicles",
        headers=headers,
        json={"vehicle_number": "123", "vehicle_type": "car"},
    )
    assert bad_res.status_code == 400

    # Add vehicle with lowercase/hyphen plate -> normalized
    create_res = client.post(
        "/api/vehicles",
        headers=headers,
        json={
            "vehicle_number": "ka-01-ab 1234",
            "vehicle_type": "car",
            "brand": "Hyundai",
            "model": "i20",
            "color": "White",
        },
    )
    assert create_res.status_code == 201
    vehicle = create_res.get_json()["data"]
    assert vehicle["vehicle_number"] == "KA01AB1234"
    assert vehicle["vehicle_type"] == "four_wheeler"
    vid = vehicle["id"]

    # Duplicate plate rejected
    dup_res = client.post(
        "/api/vehicles",
        headers=other_headers,
        json={"vehicle_number": "KA01AB1234", "vehicle_type": "four_wheeler"},
    )
    assert dup_res.status_code == 409

    # Ownership isolation
    list_res = client.get("/api/vehicles", headers=headers)
    assert list_res.status_code == 200
    assert list_res.get_json()["meta"]["count"] == 1

    other_list = client.get("/api/vehicles", headers=other_headers)
    assert other_list.status_code == 200
    assert other_list.get_json()["meta"]["count"] == 0

    forbidden_get = client.get(f"/api/vehicles/{vid}", headers=other_headers)
    assert forbidden_get.status_code == 403

    # Update vehicle
    upd_res = client.put(
        f"/api/vehicles/{vid}",
        headers=headers,
        json={"color": "Silver", "model": "i20 N-Line"},
    )
    assert upd_res.status_code == 200
    assert upd_res.get_json()["data"]["color"] == "Silver"

    # Delete vehicle
    del_res = client.delete(f"/api/vehicles/{vid}", headers=headers)
    assert del_res.status_code == 200

    missing_res = client.get(f"/api/vehicles/{vid}", headers=headers)
    assert missing_res.status_code == 404
