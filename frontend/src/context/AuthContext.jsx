import { createContext, useContext, useEffect, useState } from "react";
import { api } from "../services/api";

const AuthContext = createContext(null);
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const handleExpired = () => setUser(null);
    window.addEventListener("sdai:auth-expired", handleExpired);
    const token = localStorage.getItem("sdai-token");
    if (!token) {
      setLoading(false);
      return () => window.removeEventListener("sdai:auth-expired", handleExpired);
    }
    api.me()
      .then(setUser)
      .catch(() => localStorage.removeItem("sdai-token"))
      .finally(() => setLoading(false));
    return () => window.removeEventListener("sdai:auth-expired", handleExpired);
  }, []);
  async function login(username, password) {
    const result = await api.login(username, password);
    localStorage.setItem("sdai-token", result.access_token);
    setUser(result.user);
  }
  async function logout() {
    const monitoringSession = localStorage.getItem("sdai-monitor-session-id");
    if (monitoringSession) {
      try { await api.stopMonitoring(monitoringSession); } catch { /* Backend cleanup also expires idle sessions. */ }
      localStorage.removeItem("sdai-monitor-session-id");
    }
    localStorage.removeItem("sdai-token");
    setUser(null);
  }
  return <AuthContext.Provider value={{ user, loading, login, logout }}>{children}</AuthContext.Provider>;
}
export function useAuth() { return useContext(AuthContext); }
