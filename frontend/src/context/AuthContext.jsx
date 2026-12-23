import { createContext, useEffect, useState } from "react";
import api from "../services/api.js";

export const AuthContext = createContext(null);

const saved = () => {
  try { return JSON.parse(localStorage.getItem("user")); } catch { return null; }
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const keep = (u) => { setUser(u); localStorage.setItem("user", JSON.stringify(u)); };
  const clear = () => { localStorage.removeItem("token"); localStorage.removeItem("user"); setUser(null); };

  useEffect(() => {
    if (!localStorage.getItem("token")) return setLoading(false);
    api.get("/auth/me")
      .then((res) => keep(res.data))
      .catch((err) => (err.response ? clear() : setUser(saved())))  // offline: keep the saved login
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    localStorage.setItem("token", data.access_token);
    keep(data.user);
  };
  const register = async (username, email, password) => {
    await api.post("/auth/register", { username, email, password });
    await login(email, password);
  };
  const logout = async () => {
    try { await api.post("/auth/logout"); } catch { /* token may already be invalid */ }
    clear();
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
