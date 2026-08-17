from .helpers import login_headers


def _register_device(client, headers, hostname="test-host"):
    resp = client.post("/api/devices", json={"hostname": hostname, "ip_address": "10.0.0.50"}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_heartbeat_over_threshold_marks_degraded_and_alerts(client, seeded_users):
    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    device = _register_device(client, tech_headers)

    # Heartbeat is intentionally unauthenticated (an agent, not a human, calls it).
    resp = client.post(
        f"/api/devices/{device['id']}/heartbeat",
        json={"cpu_usage": 96, "memory_usage": 40, "disk_usage": 30},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "degraded"

    alerts = client.get("/api/alerts", headers=tech_headers).json()
    assert any(a["device_id"] == device["id"] for a in alerts)


def test_healthy_heartbeat_stays_online_no_alert(client, seeded_users):
    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    device = _register_device(client, tech_headers, hostname="healthy-host")

    resp = client.post(
        f"/api/devices/{device['id']}/heartbeat",
        json={"cpu_usage": 20, "memory_usage": 30, "disk_usage": 40},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "online"


def test_backup_trigger_produces_success_record(client, seeded_users):
    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    resp = client.post("/api/backups/run", headers=tech_headers)
    assert resp.status_code == 202
    body = resp.json()
    assert body["status"] == "success"
    assert body["checksum"]

    history = client.get("/api/backups", headers=tech_headers).json()
    assert len(history) == 1


def test_employee_cannot_trigger_backup(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    resp = client.post("/api/backups/run", headers=emp_headers)
    assert resp.status_code == 403


def test_kpi_report_shape(client, seeded_users):
    mgr_headers = login_headers(client, "manager@itops-dashboard.com")
    resp = client.get("/api/reports/kpis", headers=mgr_headers)
    assert resp.status_code == 200
    body = resp.json()
    for key in ("tickets_by_status", "tickets_by_priority", "assets_total", "devices_total"):
        assert key in body


def test_ai_summarize_requires_staff_role(client, seeded_users):
    emp_headers = login_headers(client, "employee@itops-dashboard.com")
    ticket = client.post(
        "/api/tickets",
        json={
            "title": "VPN connection keeps dropping",
            "description": "The VPN connection drops every few minutes and won't reconnect automatically.",
        },
        headers=emp_headers,
    ).json()

    denied = client.post(f"/api/ai/tickets/{ticket['id']}/summarize", headers=emp_headers)
    assert denied.status_code == 403

    tech_headers = login_headers(client, "tech@itops-dashboard.com")
    allowed = client.post(f"/api/ai/tickets/{ticket['id']}/summarize", headers=tech_headers)
    assert allowed.status_code == 200
    body = allowed.json()
    assert body["provider"] == "local-heuristic"
    assert "VPN" in body["summary"]
    assert "VPN" in body["suggested_fix"]
