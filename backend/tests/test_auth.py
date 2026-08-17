from .helpers import get_token, login_headers


def test_register_creates_employee(client, seeded_roles):
    resp = client.post(
        "/api/auth/register",
        json={"email": "new.hire@itops-dashboard.com", "full_name": "New Hire", "password": "SuperSecret1"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["email"] == "new.hire@itops-dashboard.com"
    assert body["role"]["name"] == "employee"


def test_register_duplicate_email_rejected(client, seeded_roles):
    payload = {"email": "dupe@itops-dashboard.com", "full_name": "Dupe", "password": "SuperSecret1"}
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201
    second = client.post("/api/auth/register", json=payload)
    assert second.status_code == 400


def test_login_success_returns_token_and_user(client, seeded_users):
    token = get_token(client, "employee@itops-dashboard.com")
    assert token

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "employee@itops-dashboard.com"
    assert me.json()["role"]["name"] == "employee"


def test_login_wrong_password_rejected(client, seeded_users):
    resp = client.post(
        "/api/auth/login", data={"username": "employee@itops-dashboard.com", "password": "wrong-password"}
    )
    assert resp.status_code == 401


def test_unauthenticated_request_rejected(client, seeded_users):
    resp = client.get("/api/tickets")
    assert resp.status_code == 401


def test_headers_helper_smoke(client, seeded_users):
    # exercises the login_headers convenience helper used by the other test modules
    headers = login_headers(client, "admin@itops-dashboard.com")
    resp = client.get("/api/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["role"]["name"] == "admin"
