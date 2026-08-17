import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import StatusBadge from "../components/StatusBadge";
import api from "../api/client";
import { useAuth } from "../api/AuthContext";

function UsageBar({ label, value }) {
  const tone = value >= 90 ? "critical" : value >= 75 ? "warn" : "good";
  return (
    <div style={{ marginBottom: 8 }}>
      <div className="flex justify-between" style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 3 }}>
        <span>{label}</span>
        <span>{value.toFixed(0)}%</span>
      </div>
      <div style={{ height: 5, borderRadius: 3, background: "var(--border)" }}>
        <div
          style={{
            height: "100%",
            width: `${Math.min(value, 100)}%`,
            borderRadius: 3,
            background: `var(--status-${tone})`,
          }}
        />
      </div>
    </div>
  );
}

export default function Monitoring() {
  const { canManageAssets } = useAuth();
  const [devices, setDevices] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  function load() {
    Promise.all([api.get("/devices"), api.get("/alerts")])
      .then(([d, a]) => {
        setDevices(d.data);
        setAlerts(a.data);
      })
      .finally(() => setLoading(false));
  }

  useEffect(load, []);

  async function acknowledge(id) {
    await api.post(`/alerts/${id}/acknowledge`);
    setAlerts((prev) => prev.map((a) => (a.id === id ? { ...a, acknowledged: true } : a)));
  }

  if (loading) {
    return (
      <Layout title="Monitoring">
        <div className="page-loading"><div className="spinner" /></div>
      </Layout>
    );
  }

  return (
    <Layout title="Monitoring">
      <div className="grid-2">
        <div>
          <h2 className="eyebrow" style={{ marginBottom: 12 }}>Devices</h2>
          <div className="grid-cards">
            {devices.map((d) => (
              <div key={d.id} className="panel panel-body">
                <div className="flex justify-between items-center mb-4">
                  <span style={{ fontWeight: 600, fontFamily: "var(--font-display)", fontSize: 13 }}>
                    {d.hostname}
                  </span>
                  <StatusBadge value={d.status} />
                </div>
                <UsageBar label="CPU" value={d.cpu_usage} />
                <UsageBar label="Memory" value={d.memory_usage} />
                <UsageBar label="Disk" value={d.disk_usage} />
                <div className="text-muted" style={{ fontSize: 11, marginTop: 8 }}>
                  {d.ip_address || "no IP"} · last heartbeat {new Date(d.last_heartbeat).toLocaleTimeString()}
                </div>
              </div>
            ))}
            {devices.length === 0 && <div className="empty-state">No devices registered yet.</div>}
          </div>
        </div>

        <div>
          <h2 className="eyebrow" style={{ marginBottom: 12 }}>Alerts</h2>
          <div className="panel">
            <div className="panel-body flex-col gap-3">
              {alerts.length === 0 && <div className="text-muted" style={{ fontSize: 13 }}>No alerts.</div>}
              {alerts.map((a) => (
                <div key={a.id} className="flex items-center gap-3" style={{ opacity: a.acknowledged ? 0.5 : 1 }}>
                  <StatusBadge value={a.severity} />
                  <span style={{ fontSize: 13, flex: 1 }}>{a.message}</span>
                  {canManageAssets && !a.acknowledged && (
                    <button className="btn btn-ghost btn-sm" onClick={() => acknowledge(a.id)}>
                      Ack
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </Layout>
  );
}
