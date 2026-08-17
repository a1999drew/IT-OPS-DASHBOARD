import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../api/AuthContext";

export default function Login() {
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("admin@itops-dashboard.com");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    const result = await login(email, password);
    setBusy(false);
    if (result.ok) navigate("/");
    else setError(result.message);
  }

  return (
    <div className="login-screen">
      <div className="panel login-card">
        <div className="sidebar-brand">
          <span className="dot" />
          IT OPS DASHBOARD
        </div>
        {error && <div className="error-banner">{error}</div>}
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>Email</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="field">
            <label>Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoFocus
            />
          </div>
          <button className="btn btn-primary" type="submit" style={{ width: "100%" }} disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <div className="login-hint">
          demo accounts (password: ChangeMe123!)
          <br />
          admin@itops-dashboard.com · technician: tech@…
          <br />
          manager@itops-dashboard.com · employee@…
        </div>
      </div>
    </div>
  );
}
