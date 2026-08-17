import { useEffect, useRef, useState } from "react";
import Layout from "../components/Layout";
import api, { apiErrorMessage } from "../api/client";

function KpiTile({ label, value }) {
  return (
    <div className="panel panel-body">
      <div className="eyebrow" style={{ marginBottom: 6 }}>{label}</div>
      <div style={{ fontFamily: "var(--font-display)", fontSize: 24, fontWeight: 600 }}>{value}</div>
    </div>
  );
}

export default function Reports() {
  const [kpis, setKpis] = useState(null);
  const [reports, setReports] = useState([]);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [lastAnalysis, setLastAnalysis] = useState(null);
  const fileInput = useRef(null);

  function load() {
    api.get("/reports/kpis").then((res) => setKpis(res.data));
    api.get("/reports").then((res) => setReports(res.data));
  }
  useEffect(load, []);

  async function generateSnapshot() {
    await api.post("/reports/generate");
    load();
  }

  async function handleFile(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    const formData = new FormData();
    formData.append("file", file);
    try {
      const res = await api.post("/reports/analyze-log", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setLastAnalysis(res.data);
      load();
    } catch (err) {
      setError(apiErrorMessage(err, "Log analysis failed."));
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  return (
    <Layout title="Reports">
      {error && <div className="error-banner">{error}</div>}
      {kpis && (
        <div className="grid-cards mb-4">
          <KpiTile label="Open tickets" value={kpis.tickets_by_status.open || 0} />
          <KpiTile label="In progress" value={kpis.tickets_by_status.in_progress || 0} />
          <KpiTile label="Avg resolution" value={kpis.avg_resolution_hours != null ? `${kpis.avg_resolution_hours}h` : "—"} />
          <KpiTile label="Devices online" value={`${kpis.devices_online}/${kpis.devices_total}`} />
          <KpiTile label="Open alerts" value={kpis.open_alerts} />
          <KpiTile label="Backup success (30d)" value={kpis.backup_success_rate_30d != null ? `${kpis.backup_success_rate_30d}%` : "—"} />
        </div>
      )}

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <h2>Report history</h2>
            <button className="btn btn-ghost btn-sm" onClick={generateSnapshot}>+ Snapshot current KPIs</button>
          </div>
          <div className="panel-body table-wrap">
            {reports.length === 0 ? (
              <div className="empty-state">No saved reports yet.</div>
            ) : (
              <table>
                <thead>
                  <tr><th>Title</th><th>Kind</th><th>Generated</th></tr>
                </thead>
                <tbody>
                  {reports.map((r) => (
                    <tr key={r.id}>
                      <td>{r.title}</td>
                      <td className="text-secondary">{r.kind}</td>
                      <td className="text-muted">{new Date(r.generated_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header"><h2>Log analysis</h2></div>
          <div className="panel-body">
            <p className="text-muted" style={{ fontSize: 12.5, marginTop: 0 }}>
              Upload a .log/.txt file to scan for CRITICAL/ERROR/WARNING entries. A report is
              generated automatically, and a critical alert is raised if serious issues are found.
            </p>
            <input
              ref={fileInput}
              type="file"
              accept=".log,.txt"
              onChange={handleFile}
              disabled={uploading}
              style={{ marginBottom: 12 }}
            />
            {uploading && <div className="text-muted" style={{ fontSize: 12 }}>Analyzing…</div>}
            {lastAnalysis && (
              <div style={{ fontSize: 13 }}>
                <div className="eyebrow" style={{ margin: "12px 0 6px" }}>Result</div>
                {(() => {
                  const data = JSON.parse(lastAnalysis.data);
                  return (
                    <div className="flex gap-2" style={{ flexWrap: "wrap" }}>
                      {Object.entries(data.counts).map(([level, count]) => (
                        <span key={level} className="badge badge-neutral">{level}: {count}</span>
                      ))}
                    </div>
                  );
                })()}
              </div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  );
}
