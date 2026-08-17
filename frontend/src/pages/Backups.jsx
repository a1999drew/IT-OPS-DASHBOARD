import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import StatusBadge from "../components/StatusBadge";
import api, { apiErrorMessage } from "../api/client";
import { useAuth } from "../api/AuthContext";

export default function Backups() {
  const { canManageAssets } = useAuth();
  const [backups, setBackups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  function load() {
    api.get("/backups").then((res) => setBackups(res.data)).finally(() => setLoading(false));
  }
  useEffect(load, []);

  async function triggerBackup() {
    setRunning(true);
    setError("");
    try {
      const res = await api.post("/backups/run");
      setBackups((prev) => [res.data, ...prev]);
    } catch (err) {
      setError(apiErrorMessage(err, "Backup failed to trigger."));
    } finally {
      setRunning(false);
    }
  }

  return (
    <Layout title="Backups">
      <div className="toolbar">
        <div className="spacer" />
        {canManageAssets && (
          <button className="btn btn-primary" onClick={triggerBackup} disabled={running}>
            {running ? "Running…" : "Run backup now"}
          </button>
        )}
      </div>
      {error && <div className="error-banner">{error}</div>}

      <div className="panel">
        <div className="panel-body table-wrap" style={{ paddingTop: 0 }}>
          {loading ? (
            <div className="page-loading" style={{ height: 200 }}><div className="spinner" /></div>
          ) : backups.length === 0 ? (
            <div className="empty-state">No backups have run yet. The scheduler runs nightly at 02:00 UTC.</div>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Target</th>
                  <th>Status</th>
                  <th>Size</th>
                  <th>Checksum</th>
                  <th>Started</th>
                </tr>
              </thead>
              <tbody>
                {backups.map((b) => (
                  <tr key={b.id}>
                    <td className="font-mono text-muted">{b.id}</td>
                    <td>{b.target}</td>
                    <td><StatusBadge value={b.status} /></td>
                    <td className="text-secondary">{b.size_bytes ? `${b.size_bytes} B` : "—"}</td>
                    <td className="font-mono text-muted" style={{ fontSize: 11 }}>
                      {b.checksum ? `${b.checksum.slice(0, 16)}…` : "—"}
                    </td>
                    <td className="text-muted">{new Date(b.started_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </Layout>
  );
}
