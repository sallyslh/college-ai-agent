import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import * as api from "../services/api";
import type { Student } from "../types";

const TOKEN_KEY = "cis-college-student-token";

interface AuthContextValue {
  student: Student | null;
  token: string | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [student, setStudent] = useState<Student | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    if (!token) {
      setIsLoading(false);
      return;
    }
    api
      .getMe(token)
      .then(setStudent)
      .catch(() => {
        // Stale/expired token -- clear it rather than staying stuck "logged in".
        localStorage.removeItem(TOKEN_KEY);
        setToken(null);
        setStudent(null);
      })
      .finally(() => setIsLoading(false));
  }, [token]);

  const login = async (email: string, password: string) => {
    const result = await api.login(email, password);
    localStorage.setItem(TOKEN_KEY, result.token);
    setToken(result.token);
    setStudent(result.student);
  };

  const signup = async (fullName: string, email: string, password: string) => {
    const result = await api.signup(fullName, email, password);
    localStorage.setItem(TOKEN_KEY, result.token);
    setToken(result.token);
    setStudent(result.student);
  };

  const logout = () => {
    if (token) api.logout(token).catch(() => {});
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setStudent(null);
  };

  return (
    <AuthContext.Provider value={{ student, token, isLoading, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
