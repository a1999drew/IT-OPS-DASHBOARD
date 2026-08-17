import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import Modal from "../components/Modal";
import StatusBadge from "../components/StatusBadge";
import api, { apiErrorMessage } from "../api/client";
import { useAuth } from "../api/AuthContext";

function NewAssetModal({ onClose, onCreated }) {
  const [form, setForm] = useState({ name: "", category: "laptop", location: "", serial_number: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/assets", form);
      onCreated(res.data);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not create asset."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title="Register asset"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" form="new-asset-form" type="submit" disabled={busy}>
            {busy ? "Saving…" : "Register"}
          </button>
        </>
      }
    >
      {error && <div className="error-banner">{error}</div>}
      <form id="new-asset-form" onSubmit={submit}>
        <div className="field">
          <label>Name</label>
          <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </div>
        <div className="field">
          <label>Category</label>
          <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
            {["laptop", "desktop", "server", "printer", "network", "peripheral", "mobile"].map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Location</label>
          <input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
        </div>
        <div className="field">
          <label>Serial number</label>
          <input value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} />
        </div>
      </form>
    </Modal>
  );
}

function QrModal({ asset, onClose }) {
  return (
    <Modal title={`QR tag · ${asset.asset_tag}`} onClose={onClose}>
      <div className="flex-col items-center gap-3" style={{ alignItems: "center" }}>
        <div style={{ background: "#fff", padding: 16, borderRadius: 12 }}>
          <img src={`/api/assets/${asset.id}/qrcode`} alt={`QR code for ${asset.asset_tag}`} width={200} height={200} />
        </div>
        <p className="text-muted" style={{ fontSize: 12, textAlign: "center" }}>
          Print this sticker and attach it to the physical device. Scanning resolves to tag{" "}
          <strong>{asset.asset_tag}</strong>.
        </p>
      </div>
    </Modal>
  );
}

export default function Assets() {
  const { canManageAssets } = useAuth();
  const [assets, setAssets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [qrAsset, setQrAsset] = useState(null);

  function load() {
    setLoading(true);
    api
      .get("/assets", { params: q ? { q } : {} })
      .then((res) => setAssets(res.data))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  async function removeAsset(id) {
    if (!window.confirm("Delete this asset?")) return;
    await api.delete(`/assets/${id}`);
    setAssets((prev) => prev.filter((a) => a.id !== id));
  }

  return (
    <Layout title="Asset Inventory">
      <div className="toolbar">
        <input placeholder="Search assets…" value={q} onChange={(e) => setQ(e.target.value)} style={{ minWidth: 240 }} />
        <div className="spacer" />
        {canManageAssets && (
          <button className="btn btn-primary" onClick={() => setShowNew(true)}>+ Register asset</button>
        )}
      </div>

      <div className="panel">
        <div className="panel-body table-wrap" style={{ paddingTop: 0 }}>
          {loading ? (
            <div className="page-loading" style={{ height: 200 }}><div className="spinner" /></div>
          ) : assets.length === 0 ? (
            <div className="empty-state">No assets found.</div>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Tag</th>
                  <th>Name</th>
                  <th>Category</th>
                  <th>Location</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {assets.map((a) => (
                  <tr key={a.id}>
                    <td className="font-mono text-muted">{a.asset_tag}</td>
                    <td>{a.name}</td>
                    <td className="text-secondary">{a.category}</td>
                    <td className="text-secondary">{a.location || "—"}</td>
                    <td><StatusBadge value={a.status} /></td>
                    <td onClick={(e) => e.stopPropagation()}>
                      <div className="flex gap-2">
                        <button className="btn btn-ghost btn-sm" onClick={() => setQrAsset(a)}>QR</button>
                        {canManageAssets && (
                          <button className="btn btn-ghost btn-sm" onClick={() => removeAsset(a.id)}>Delete</button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {showNew && (
        <NewAssetModal
          onClose={() => setShowNew(false)}
          onCreated={(asset) => {
            setShowNew(false);
            setAssets((prev) => [asset, ...prev]);
          }}
        />
      )}
      {qrAsset && <QrModal asset={qrAsset} onClose={() => setQrAsset(null)} />}
    </Layout>
  );
}
