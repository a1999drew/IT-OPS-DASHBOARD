import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";
import api, { apiErrorMessage } from "../api/client";

const STATUSES = ["open", "in_progress", "resolved", "closed"];
const PRIORITIES = ["low", "medium", "high", "critical"];

function NewTicketModal({ onClose, onCreated }) {
  const [form, setForm] = useState({ title: "", description: "", priority: "medium", category: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/tickets", form);
      onCreated(res.data);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not create ticket."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title="New ticket"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" form="new-ticket-form" type="submit" disabled={busy}>
            {busy ? "Creating…" : "Create ticket"}
          </button>
        </>
      }
    >
      {error && <div className="error-banner">{error}</div>}
      <form id="new-ticket-form" onSubmit={submit}>
        <div className="field">
          <label>Title</label>
          <input
            required
            minLength={3}
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="Short summary of the issue"
          />
        </div>
        <div className="field">
          <label>Description</label>
          <textarea
            required
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            placeholder="What's happening? Steps to reproduce, error messages, etc."
          />
        </div>
        <div className="flex gap-3">
          <div className="field" style={{ flex: 1 }}>
            <label>Priority</label>
            <select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
              {PRIORITIES.map((p) => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
          </div>
          <div className="field" style={{ flex: 1 }}>
            <label>Category</label>
            <input
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              placeholder="hardware, network, software…"
            />
          </div>
        </div>
      </form>
    </Modal>
  );
}

export default function Tickets() {
  const navigate = useNavigate();
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ status: "", priority: "", q: "" });
  const [showNew, setShowNew] = useState(false);

  function load() {
    setLoading(true);
    const params = {};
    if (filters.status) params.status = filters.status;
    if (filters.priority) params.priority = filters.priority;
    if (filters.q) params.q = filters.q;
    api
      .get("/tickets", { params })
      .then((res) => setTickets(res.data))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    const timeout = setTimeout(load, 200); // debounce search typing
    return () => clearTimeout(timeout);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters]);

  return (
    <Layout title="Tickets">
      <div className="toolbar">
        <input
          placeholder="Search title & description…"
          value={filters.q}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
          style={{ minWidth: 240 }}
        />
        <select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>{s.replace("_", " ")}</option>
          ))}
        </select>
        <select value={filters.priority} onChange={(e) => setFilters({ ...filters, priority: e.target.value })}>
          <option value="">All priorities</option>
          {PRIORITIES.map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>
        <div className="spacer" />
        <button className="btn btn-primary" onClick={() => setShowNew(true)}>+ New ticket</button>
      </div>

      <div className="panel">
        <div className="panel-body table-wrap" style={{ paddingTop: 0 }}>
          {loading ? (
            <div className="page-loading" style={{ height: 200 }}>
              <div className="spinner" />
            </div>
          ) : tickets.length === 0 ? (
            <div className="empty-state">No tickets match these filters.</div>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Title</th>
                  <th>Status</th>
                  <th>Priority</th>
                  <th>Category</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {tickets.map((t) => (
                  <tr key={t.id} onClick={() => navigate(`/tickets/${t.id}`)}>
                    <td className="font-mono text-muted">{t.id}</td>
                    <td>{t.title}</td>
                    <td><StatusBadge value={t.status} /></td>
                    <td><StatusBadge value={t.priority} /></td>
                    <td className="text-secondary">{t.category || "—"}</td>
                    <td className="text-muted">{new Date(t.updated_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {showNew && (
        <NewTicketModal
          onClose={() => setShowNew(false)}
          onCreated={(ticket) => {
            setShowNew(false);
            navigate(`/tickets/${ticket.id}`);
          }}
        />
      )}
    </Layout>
  );
}
