import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import api from "../api/client";

const ROLE_NAMES = ["employee", "manager", "technician", "admin"];

function UsersPanel() {
  const [users, setUsers] = useState([]);

  function load() {
    api.get("/users").then((res) => setUsers(res.data));
  }
  useEffect(load, []);

  async function changeRole(userId, roleName) {
    await api.patch(`/users/${userId}/role`, { role_name: roleName });
    load();
  }

  async function deactivate(userId) {
    if (!window.confirm("Deactivate this user?")) return;
    await api.patch(`/users/${userId}/deactivate`);
    load();
  }

  return (
    <div className="panel">
      <div className="panel-header"><h2>Users</h2></div>
      <div className="panel-body table-wrap">
        <table>
          <thead>
            <tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th></th></tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>{u.full_name}</td>
                <td className="text-secondary">{u.email}</td>
                <td>
                  <select value={u.role.name} onChange={(e) => changeRole(u.id, e.target.value)}>
                    {ROLE_NAMES.map((r) => <option key={r} value={r}>{r}</option>)}
                  </select>
                </td>
                <td>
                  <span className={`badge ${u.is_active ? "badge-good" : "badge-critical"}`}>
                    {u.is_active ? "active" : "deactivated"}
                  </span>
                </td>
                <td onClick={(e) => e.stopPropagation()}>
                  {u.is_active && (
                    <button className="btn btn-ghost btn-sm" onClick={() => deactivate(u.id)}>Deactivate</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RolesPanel() {
  const [roles, setRoles] = useState([]);
  useEffect(() => {
    api.get("/users/roles").then((res) => setRoles(res.data));
  }, []);

  return (
    <div className="panel">
      <div className="panel-header"><h2>Roles &amp; permissions</h2></div>
      <div className="panel-body flex-col gap-4">
        {roles.map((r) => (
          <div key={r.id}>
            <div className="flex items-center gap-2" style={{ marginBottom: 6 }}>
              <span className="badge badge-info">{r.name}</span>
              <span className="text-muted" style={{ fontSize: 12 }}>{r.description}</span>
            </div>
            <div className="flex gap-2" style={{ flexWrap: "wrap" }}>
              {r.permissions.map((p) => (
                <span key={p} className="badge badge-neutral" style={{ textTransform: "none" }}>{p}</span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function AuditLogPanel() {
  const [logs, setLogs] = useState([]);
  useEffect(() => {
    api.get("/audit-logs", { params: { limit: 50 } }).then((res) => setLogs(res.data));
  }, []);

  return (
    <div className="panel">
      <div className="panel-header"><h2>Audit log</h2></div>
      <div className="panel-body table-wrap">
        <table>
          <thead>
            <tr><th>When</th><th>Action</th><th>Entity</th><th>Detail</th></tr>
          </thead>
          <tbody>
            {logs.map((l) => (
              <tr key={l.id}>
                <td className="text-muted" style={{ fontSize: 12 }}>{new Date(l.created_at).toLocaleString()}</td>
                <td><span className="badge badge-neutral">{l.action}</span></td>
                <td>{l.entity}{l.entity_id ? ` #${l.entity_id}` : ""}</td>
                <td className="text-secondary" style={{ fontSize: 12 }}>{l.detail}</td>
              </tr>
            ))}
            {logs.length === 0 && (
              <tr><td colSpan={4} className="empty-state">No audit entries yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function Admin() {
  return (
    <Layout title="Admin">
      <div className="flex-col gap-4">
        <UsersPanel />
        <RolesPanel />
        <AuditLogPanel />
      </div>
    </Layout>
  );
}
