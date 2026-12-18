"""Authentication, role enforcement, and JWT revocation tests."""


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["success"] is True
    assert body["data"]["database"] == "connected"


def test_register_login_profile_and_logout(client):
    # Register
    reg_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "9876501234",
            "password": "SecurePass99!",
        },
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.get_json()["data"]
    assert reg_data["user"]["role"] == "user"
    token = reg_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email fails
    dup_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Jane Clone",
            "email": "jane@example.com",
            "phone": "9876501234",
            "password": "SecurePass99!",
        },
    )
    assert dup_res.status_code == 409

    # Get & update profile
    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.get_json()["data"]["email"] == "jane@example.com"

    upd_res = client.put(
        "/api/auth/me",
        headers=headers,
        json={"full_name": "Jane Updated", "phone": "+919876501234"},
    )
    assert upd_res.status_code == 200
    assert upd_res.get_json()["data"]["full_name"] == "Jane Updated"

    # Change password
    cp_res = client.put(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": "SecurePass99!", "new_password": "NewSecurePass123!"},
    )
    assert cp_res.status_code == 200

    # Old password fails
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "jane@example.com", "password": "SecurePass99!"},
    )
    assert bad_login.status_code == 401

    # New password works
    good_login = client.post(
        "/api/auth/login",
        json={"email": "jane@example.com", "password": "NewSecurePass123!"},
    )
    assert good_login.status_code == 200
    new_headers = {"Authorization": f"Bearer {good_login.get_json()['data']['access_token']}"}

    # Logout revokes token
    logout_res = client.post("/api/auth/logout", headers=new_headers)
    assert logout_res.status_code == 200

    revoked_res = client.get("/api/auth/me", headers=new_headers)
    assert revoked_res.status_code == 401
    assert revoked_res.get_json()["error"] == "TOKEN_REVOKED"


def test_admin_login_rejects_standard_user(client, user_headers, admin_credentials):
    # Standard user cannot log in via admin login endpoint
    res = client.post(
        "/api/auth/admin/login",
        json={"email": user_headers["user"]["email"], "password": user_headers["password"]},
    )
    assert res.status_code == 403

    # Admin can log in via admin login endpoint
    admin_res = client.post("/api/auth/admin/login", json=admin_credentials)
    assert admin_res.status_code == 200
    assert admin_res.get_json()["data"]["user"]["role"] == "admin"
