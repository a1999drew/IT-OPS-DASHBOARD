from .helpers import login_headers


def test_only_manage_roles_can_create_asset(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    denied = client.post(
        "/api/assets",
        json={"name": "Spare Laptop", "category": "laptop"},
        headers=emp_headers,
    )
    assert denied.status_code == 403

    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    allowed = client.post(
        "/api/assets",
        json={"name": "Spare Laptop", "category": "laptop"},
        headers=tech_headers,
    )
    assert allowed.status_code == 201
    body = allowed.json()
    assert body["asset_tag"] == f"AST-{body['id']:05d}"


def test_employee_can_read_but_not_delete_asset(client, seeded_users):
    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    created = client.post(
        "/api/assets", json={"name": "Shared Printer", "category": "printer"}, headers=tech_headers
    ).json()

    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    read = client.get(f"/api/assets/{created['id']}", headers=emp_headers)
    assert read.status_code == 200

    delete_attempt = client.delete(f"/api/assets/{created['id']}", headers=emp_headers)
    assert delete_attempt.status_code == 403


def test_qrcode_endpoint_returns_png(client, seeded_users):
    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    created = client.post(
        "/api/assets", json={"name": "Badge Scanner", "category": "peripheral"}, headers=tech_headers
    ).json()

    resp = client.get(f"/api/assets/{created['id']}/qrcode", headers=tech_headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert len(resp.content) > 100  # a real PNG, not an empty stub
