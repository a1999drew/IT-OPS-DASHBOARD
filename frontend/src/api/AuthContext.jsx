import { createContext, useContext, useEffect, useMemo, useState } from "react";
import api, { apiErrorMessage } from "./client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem("itops_user");
    return raw ? JSON.parse(raw) : null;
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("itops_token");
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get("/auth/me")
      .then((res) => {
        setUser(res.data);
        localStorage.setItem("itops_user", JSON.stringify(res.data));
      })
      .catch(() => {
        localStorage.removeItem("itops_token");
        localStorage.removeItem("itops_user");
        setUser(null);
      })
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function login(email, password) {
    const form = new URLSearchParams();
    form.set("username", email);
    form.set("password", password);
    try {
      const res = await api.post("/auth/login", form, {
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
      });
      localStorage.setItem("itops_token", res.data.access_token);
      localStorage.setItem("itops_user", JSON.stringify(res.data.user));
      setUser(res.data.user);
      return { ok: true };
    } catch (err) {
      return { ok: false, message: apiErrorMessage(err, "Login failed.") };
    }
  }

  function logout() {
    localStorage.removeItem("itops_token");
    localStorage.removeItem("itops_user");
    setUser(null);
  }

  const value = useMemo(
    () => ({
      user,
      loading,
      login,
      logout,
      isStaff: user ? ["admin", "manager", "technician"].includes(user.role.name) : false,
      isAdmin: user ? user.role.name === "admin" : false,
      canManageAssets: user ? ["admin", "technician"].includes(user.role.name) : false,
    }),
    [user, loading]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
