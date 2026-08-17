from .helpers import login_headers


def _create_ticket(client, headers, title="Test ticket", **overrides):
    payload = {
        "title": title,
        "description": "Something is broken and needs looking at.",
        "priority": "medium",
        "category": "hardware",
    }
    payload.update(overrides)
    resp = client.post("/api/tickets", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_employee_only_sees_own_tickets(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    mgr_headers = login_headers(client, "manager@itops-dashboard.com")

    _create_ticket(client, emp_headers, title="Employee's own ticket")
    _create_ticket(client, mgr_headers, title="Manager's ticket")

    emp_view = client.get("/api/tickets", headers=emp_headers).json()
    assert len(emp_view) == 1
    assert emp_view[0]["title"] == "Employee's own ticket"

    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    staff_view = client.get("/api/tickets", headers=tech_headers).json()
    assert len(staff_view) == 2


def test_employee_cannot_change_status_or_delete(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    ticket = _create_ticket(client, emp_headers)

    forbidden_update = client.patch(
        f"/api/tickets/{ticket['id']}", json={"status": "closed"}, headers=emp_headers
    )
    assert forbidden_update.status_code == 403

    forbidden_delete = client.delete(f"/api/tickets/{ticket['id']}", headers=emp_headers)
    assert forbidden_delete.status_code == 403


def test_employee_cannot_view_others_ticket_by_id(client, seeded_users):
    mgr_headers = login_headers(client, "manager@itops-dashboard.com")
    ticket = _create_ticket(client, mgr_headers, title="Manager only")

    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    resp = client.get(f"/api/tickets/{ticket['id']}", headers=emp_headers)
    assert resp.status_code == 403


def test_technician_can_update_status_and_it_sets_resolved_at(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    ticket = _create_ticket(client, emp_headers)

    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    resp = client.patch(
        f"/api/tickets/{ticket['id']}", json={"status": "resolved"}, headers=tech_headers
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "resolved"
    assert body["resolved_at"] is not None


def test_only_admin_can_delete_ticket(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    ticket = _create_ticket(client, emp_headers)

    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    tech_attempt = client.delete(f"/api/tickets/{ticket['id']}", headers=tech_headers)
    assert tech_attempt.status_code == 403

    admin_headers = login_headers(client, "admin@itops-dashboard.com")
    admin_attempt = client.delete(f"/api/tickets/{ticket['id']}", headers=admin_headers)
    assert admin_attempt.status_code == 204


def test_assign_comment_and_notification_flow(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    ticket = _create_ticket(client, emp_headers)

    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    tech_id = seeded_users["technician"]
    assign_resp = client.post(
        f"/api/tickets/{ticket['id']}/assign",
        params={"assignee_id": tech_id},
        headers=tech_headers,
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["status"] == "in_progress"

    comment_resp = client.post(
        f"/api/tickets/{ticket['id']}/comments",
        json={"body": "Looking into this now."},
        headers=tech_headers,
    )
    assert comment_resp.status_code == 201

    comments = client.get(f"/api/tickets/{ticket['id']}/comments", headers=emp_headers).json()
    assert len(comments) == 1
    assert comments[0]["body"] == "Looking into this now."

    notifications = client.get("/api/notifications", headers=emp_headers).json()
    assert any("comment" in n["message"].lower() for n in notifications)
