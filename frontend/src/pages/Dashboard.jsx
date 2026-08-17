import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout";
import StatusBadge from "../components/StatusBadge";
import api from "../api/client";
import { useAuth } from "../api/AuthContext";

export default function Dashboard() {
  const { user, isStaff } = useAuth();
  const navigate = useNavigate();
  const [tickets, setTickets] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [kpis, setKpis] = useState(null);
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const calls = [
      api.get("/tickets", { params: { limit: 6 } }),
      api.get("/devices"),
      api.get("/alerts", { params: { acknowledged: false } }),
    ];
    if (isStaff) calls.push(api.get("/reports/kpis"));

    Promise.all(calls)
      .then(([ticketsRes, devicesRes, alertsRes, kpiRes]) => {
        setTickets(ticketsRes.data);
        setDevices(devicesRes.data);
        setAlerts(alertsRes.data);
        if (kpiRes) setKpis(kpiRes.data);
      })
      .finally(() => setLoading(false));
  }, [isStaff]);

  const devicesOnline = devices.filter((d) => d.status === "online").length;
  const devicesDegradedOrOffline = devices.filter((d) => d.status !== "online").length;

  return (
    <Layout title={`Welcome back, ${user?.full_name?.split(" ")[0] || ""}`}>
      {loading ? (
        <div className="page-loading">
          <div className="spinner" />
        </div>
      ) : (
        <>
          <div className="status-strip">
            <div className="status-cell">
              <span className="label">Open Tickets</span>
              <span className="value">{kpis ? kpis.tickets_by_status.open || 0 : "—"}</span>
            </div>
            <div className="status-cell">
              <span className="label">Devices Online</span>
              <span className={`value ${devicesDegradedOrOffline > 0 ? "warn" : "good"}`}>
                {devicesOnline}/{devices.length}
              </span>
            </div>
            <div className="status-cell">
              <span className="label">
                {alerts.length > 0 && <span className="pulse-dot" />} Open Alerts
              </span>
              <span className={`value ${alerts.length > 0 ? "critical" : "good"}`}>{alerts.length}</span>
            </div>
            <div className="status-cell">
              <span className="label">Backup Success (30d)</span>
              <span className="value">
                {kpis?.backup_success_rate_30d != null ? `${kpis.backup_success_rate_30d}%` : "—"}
              </span>
            </div>
            <div className="status-cell">
              <span className="label">Avg Resolution</span>
              <span className="value">
                {kpis?.avg_resolution_hours != null ? `${kpis.avg_resolution_hours}h` : "—"}
              </span>
            </div>
          </div>

          <div className="grid-2">
            <div className="panel">
              <div className="panel-header">
                <h2>Recent Tickets</h2>
                <button className="btn btn-ghost btn-sm" onClick={() => navigate("/tickets")}>
                  View all →
                </button>
              </div>
              <div className="panel-body table-wrap">
                {tickets.length === 0 ? (
                  <div className="empty-state">No tickets yet.</div>
                ) : (
                  <table>
                    <thead>
                      <tr>
                        <th>Title</th>
                        <th>Status</th>
                        <th>Priority</th>
                      </tr>
                    </thead>
                    <tbody>
                      {tickets.map((t) => (
                        <tr key={t.id} onClick={() => navigate(`/tickets/${t.id}`)}>
                          <td>#{t.id} {t.title}</td>
                          <td><StatusBadge value={t.status} /></td>
                          <td><StatusBadge value={t.priority} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>

            <div className="panel">
              <div className="panel-header">
                <h2>Active Alerts</h2>
                <button className="btn btn-ghost btn-sm" onClick={() => navigate("/monitoring")}>
                  Monitoring →
                </button>
              </div>
              <div className="panel-body">
                {alerts.length === 0 ? (
                  <div className="empty-state">No active alerts. All clear.</div>
                ) : (
                  <div className="flex-col gap-3">
                    {alerts.slice(0, 6).map((a) => (
                      <div key={a.id} className="flex items-center gap-3">
                        <StatusBadge value={a.severity} />
                        <span style={{ fontSize: 13 }}>{a.message}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </Layout>
  );
}
