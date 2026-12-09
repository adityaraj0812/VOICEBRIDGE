import React, { createContext, useContext, useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "../api/client";
import type { SystemStatus, User } from "../types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  systemStatus: SystemStatus | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string, department: string) => Promise<void>;
  logout: () => void;
  refreshStatus: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);

  const refreshStatus = async () => {
    try {
      const st = await api.getSystemStatus();
      setSystemStatus(st);
    } catch {
      // ignore if logged out
    }
  };

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .me()
      .then((u) => {
        setUser(u);
        return refreshStatus();
      })
      .catch(() => {
        setStoredToken(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await api.login(email, password);
    setStoredToken(res.access_token);
    setUser(res.user);
    await refreshStatus();
  };

  const register = async (email: string, fullName: string, password: string, department: string) => {
    const res = await api.register(email, fullName, password, department);
    setStoredToken(res.access_token);
    setUser(res.user);
    await refreshStatus();
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
    setSystemStatus(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        systemStatus,
        login,
        register,
        logout,
        refreshStatus,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
