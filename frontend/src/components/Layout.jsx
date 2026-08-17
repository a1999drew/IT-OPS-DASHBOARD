import { useEffect, useRef, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../api/AuthContext";
import api from "../api/client";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: "◆", exact: true },
  { to: "/tickets", label: "Tickets", icon: "☰" },
  { to: "/assets", label: "Assets", icon: "▣" },
  { to: "/monitoring", label: "Monitoring", icon: "◎" },
  { to: "/backups", label: "Backups", icon: "⟲", roles: ["admin", "technician", "manager"] },
  { to: "/reports", label: "Reports", icon: "▤", roles: ["admin", "technician", "manager"] },
  { to: "/admin", label: "Admin", icon: "⚙", roles: ["admin"] },
];

function initials(name) {
  return name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function NotificationsBell() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const ref = useRef(null);

  useEffect(() => {
    api.get("/notifications").then((res) => setItems(res.data));
    const onClick = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const unread = items.filter((n) => !n.is_read).length;

  async function markRead(id) {
    await api.post(`/notifications/${id}/read`);
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
  }

  return (
    <div style={{ position: "relative" }} ref={ref}>
      <button className="btn btn-ghost" onClick={() => setOpen((o) => !o)} aria-label="Notifications">
        🔔 {unread > 0 && <span className="badge badge-critical">{unread}</span>}
      </button>
      {open && (
        <div
          className="panel"
          style={{ position: "absolute", right: 0, top: "110%", width: 320, zIndex: 30, maxHeight: 360, overflowY: "auto" }}
        >
          <div className="panel-header">
            <h2>Notifications</h2>
          </div>
          <div className="panel-body" style={{ paddingTop: 12 }}>
            {items.length === 0 && <div className="text-muted" style={{ fontSize: 13 }}>You're all caught up.</div>}
            {items.map((n) => (
              <div
                key={n.id}
                onClick={() => !n.is_read && markRead(n.id)}
                style={{
                  padding: "8px 0",
                  borderBottom: "1px solid var(--border)",
                  fontSize: 13,
                  opacity: n.is_read ? 0.55 : 1,
                  cursor: n.is_read ? "default" : "pointer",
                }}
              >
                {n.message}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Layout({ children, title }) {
  const { user, logout, isAdmin, isStaff } = useAuth();
  const navigate = useNavigate();

  const visibleItems = NAV_ITEMS.filter((item) => {
    if (!item.roles) return true;
    return user && item.roles.includes(user.role.name);
  });

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <span className="dot" />
          IT OPS
        </div>
        <nav>
          {visibleItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.exact}
              className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}
            >
              <span className="icon">{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="user-chip">
            <div className="avatar">{user ? initials(user.full_name) : "?"}</div>
            <div className="meta">
              <span className="name">{user?.full_name}</span>
              <span className="role">{user?.role?.name}</span>
            </div>
            <button className="logout-btn" onClick={handleLogout} title="Log out">
              ⏻
            </button>
          </div>
        </div>
      </aside>
      <div className="main-column">
        <header className="topbar">
          <h1>{title}</h1>
          <div className="topbar-actions">
            {isStaff && <NotificationsBell />}
            {isAdmin && <span className="badge badge-info">admin</span>}
          </div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
