import { createContext, useContext, useState, type ReactNode } from "react";
import * as api from "../services/api";

// Separate from AuthContext on purpose -- admin and student are different
// identity concepts with different tokens. A single shared admin password
// (see backend/app/services/admin_auth.py) -- there's one admin today, not
// per-admin accounts.
const TOKEN_KEY = "cis-college-admin-token";

interface AdminAuthContextValue {
  token: string | null;
  isLoggedIn: boolean;
  login: (password: string) => Promise<void>;
  logout: () => void;
}

const AdminAuthContext = createContext<AdminAuthContextValue | null>(null);

export function AdminAuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));

  const login = async (password: string) => {
    const result = await api.adminLogin(password);
    localStorage.setItem(TOKEN_KEY, result.token);
    setToken(result.token);
  };

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
  };

  return (
    <AdminAuthContext.Provider value={{ token, isLoggedIn: !!token, login, logout }}>
      {children}
    </AdminAuthContext.Provider>
  );
}

export function useAdminAuth(): AdminAuthContextValue {
  const ctx = useContext(AdminAuthContext);
  if (!ctx) throw new Error("useAdminAuth must be used within AdminAuthProvider");
  return ctx;
}
