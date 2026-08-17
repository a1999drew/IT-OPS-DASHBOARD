import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Layout from "../components/Layout";
import StatusBadge from "../components/StatusBadge";
import api, { apiErrorMessage } from "../api/client";
import { useAuth } from "../api/AuthContext";

const STATUSES = ["open", "in_progress", "resolved", "closed"];

export default function TicketDetail() {
  const { ticketId } = useParams();
  const navigate = useNavigate();
  const { isStaff, isAdmin } = useAuth();

  const [ticket, setTicket] = useState(null);
  const [comments, setComments] = useState([]);
  const [staff, setStaff] = useState([]);
  const [newComment, setNewComment] = useState("");
  const [error, setError] = useState("");
  const [summary, setSummary] = useState(null);
  const [summarizing, setSummarizing] = useState(false);
  const [loading, setLoading] = useState(true);

  function loadAll() {
    setLoading(true);
    Promise.all([
      api.get(`/tickets/${ticketId}`),
      api.get(`/tickets/${ticketId}/comments`),
      isStaff ? api.get("/users") : Promise.resolve({ data: [] }),
    ])
      .then(([t, c, u]) => {
        setTicket(t.data);
        setComments(c.data);
        setStaff(u.data.filter((usr) => ["admin", "technician", "manager"].includes(usr.role.name)));
      })
      .catch((err) => setError(apiErrorMessage(err, "Could not load this ticket.")))
      .finally(() => setLoading(false));
  }

  useEffect(loadAll, [ticketId, isStaff]); // eslint-disable-line react-hooks/exhaustive-deps

  async function updateField(field, value) {
    try {
      const res = await api.patch(`/tickets/${ticketId}`, { [field]: value });
      setTicket(res.data);
    } catch (err) {
      setError(apiErrorMessage(err, "Update failed."));
    }
  }

  async function submitComment(e) {
    e.preventDefault();
    if (!newComment.trim()) return;
    const res = await api.post(`/tickets/${ticketId}/comments`, { body: newComment });
    setComments((prev) => [...prev, res.data]);
    setNewComment("");
  }

  async function runSummarize() {
    setSummarizing(true);
    try {
      const res = await api.post(`/ai/tickets/${ticketId}/summarize`);
      setSummary(res.data);
    } catch (err) {
      setError(apiErrorMessage(err, "AI summary failed."));
    } finally {
      setSummarizing(false);
    }
  }

  async function deleteTicket() {
    if (!window.confirm("Delete this ticket permanently?")) return;
    await api.delete(`/tickets/${ticketId}`);
    navigate("/tickets");
  }

  if (loading) {
    return (
      <Layout title="Ticket">
        <div className="page-loading"><div className="spinner" /></div>
      </Layout>
    );
  }

  if (!ticket) {
    return (
      <Layout title="Ticket">
        <div className="error-banner">{error || "Ticket not found."}</div>
      </Layout>
    );
  }

  return (
    <Layout title={`#${ticket.id} ${ticket.title}`}>
      {error && <div className="error-banner">{error}</div>}
      <div className="grid-2">
        <div className="flex-col gap-4">
          <div className="panel">
            <div className="panel-body">
              <div className="flex items-center gap-2 mb-4">
                <StatusBadge value={ticket.status} />
                <StatusBadge value={ticket.priority} />
                {ticket.category && <span className="badge badge-neutral">{ticket.category}</span>}
              </div>
              <p style={{ whiteSpace: "pre-wrap", fontSize: 14 }}>{ticket.description}</p>
              <div className="text-muted" style={{ fontSize: 12, marginTop: 12 }}>
                Opened by {ticket.requester.full_name} on {new Date(ticket.created_at).toLocaleString()}
                {ticket.assignee && <> · assigned to {ticket.assignee.full_name}</>}
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header"><h2>Activity</h2></div>
            <div className="panel-body flex-col gap-3">
              {comments.length === 0 && <div className="text-muted" style={{ fontSize: 13 }}>No comments yet.</div>}
              {comments.map((c) => (
                <div key={c.id} style={{ borderBottom: "1px solid var(--border)", paddingBottom: 12 }}>
                  <div className="flex items-center gap-2" style={{ marginBottom: 4 }}>
                    <span style={{ fontWeight: 600, fontSize: 13 }}>{c.author.full_name}</span>
                    <span className="text-muted" style={{ fontSize: 11 }}>
                      {new Date(c.created_at).toLocaleString()}
                    </span>
                  </div>
                  <div style={{ fontSize: 13.5 }}>{c.body}</div>
                </div>
              ))}
              <form onSubmit={submitComment} className="flex gap-2" style={{ marginTop: 8 }}>
                <input
                  style={{
                    flex: 1, background: "var(--bg)", border: "1px solid var(--border-strong)",
                    borderRadius: "var(--radius-sm)", padding: "9px 11px", color: "var(--text-primary)",
                  }}
                  placeholder="Add a comment…"
                  value={newComment}
                  onChange={(e) => setNewComment(e.target.value)}
                />
                <button className="btn btn-primary" type="submit">Post</button>
              </form>
            </div>
          </div>
        </div>

        <div className="flex-col gap-4">
          {isStaff && (
            <div className="panel">
              <div className="panel-header"><h2>Manage</h2></div>
              <div className="panel-body flex-col gap-3">
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Status</label>
                  <select value={ticket.status} onChange={(e) => updateField("status", e.target.value)}>
                    {STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
                  </select>
                </div>
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Assignee</label>
                  <select
                    value={ticket.assignee?.id || ""}
                    onChange={(e) =>
                      api
                        .post(`/tickets/${ticketId}/assign`, null, { params: { assignee_id: e.target.value } })
                        .then((res) => setTicket(res.data))
                    }
                  >
                    <option value="">Unassigned</option>
                    {staff.map((s) => (
                      <option key={s.id} value={s.id}>{s.full_name} ({s.role.name})</option>
                    ))}
                  </select>
                </div>
                {isAdmin && (
                  <button className="btn btn-danger" onClick={deleteTicket} style={{ marginTop: 8 }}>
                    Delete ticket
                  </button>
                )}
              </div>
            </div>
          )}

          {isStaff && (
            <div className="panel">
              <div className="panel-header"><h2>AI Assistant</h2></div>
              <div className="panel-body">
                <button className="btn" onClick={runSummarize} disabled={summarizing} style={{ width: "100%" }}>
                  {summarizing ? "Thinking…" : "Summarize & suggest fix"}
                </button>
                {summary && (
                  <div style={{ marginTop: 12, fontSize: 13 }}>
                    <div className="eyebrow" style={{ marginBottom: 4 }}>Summary</div>
                    <p style={{ margin: "0 0 12px" }}>{summary.summary}</p>
                    <div className="eyebrow" style={{ marginBottom: 4 }}>Suggested fix</div>
                    <p style={{ margin: 0 }}>{summary.suggested_fix}</p>
                    <div className="text-muted" style={{ fontSize: 11, marginTop: 8 }}>
                      via {summary.provider} · confidence {(summary.confidence * 100).toFixed(0)}%
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}
