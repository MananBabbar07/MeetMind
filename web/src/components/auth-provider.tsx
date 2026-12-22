"use client";

import * as React from "react";
import { getAccessToken, setAccessToken } from "@/lib/auth-memory";
import type { MembershipSummary, UserProfile } from "@/lib/types";

interface AuthContextValue {
  user: UserProfile | null;
  memberships: MembershipSummary[];
  activeOrgId: string | null;
  loading: boolean;
  setActiveOrgId: (orgId: string) => void;
  refreshSession: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }): React.JSX.Element {
  const [user, setUser] = React.useState<UserProfile | null>(null);
  const [memberships, setMemberships] = React.useState<MembershipSummary[]>([]);
  const [activeOrgId, setActiveOrgIdState] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);

  const applyMemberships = React.useCallback((items: MembershipSummary[]) => {
    setMemberships(items);
    const saved = window.localStorage.getItem("meetmind_org_id");
    if (saved && items.some((m) => m.org_id === saved)) {
      setActiveOrgIdState(saved);
    } else if (items[0]) {
      setActiveOrgIdState(items[0].org_id);
      window.localStorage.setItem("meetmind_org_id", items[0].org_id);
    } else {
      setActiveOrgIdState(null);
    }
  }, []);

  const refreshSession = React.useCallback(async () => {
    const resp = await fetch("/api/auth/session", { credentials: "include" });
    if (!resp.ok) {
      setAccessToken(null);
      setUser(null);
      setMemberships([]);
      setActiveOrgIdState(null);
      return;
    }
    const data = (await resp.json()) as {
      user: UserProfile;
      memberships: MembershipSummary[];
      access_token: string;
    };
    setAccessToken(data.access_token);
    setUser(data.user);
    applyMemberships(data.memberships);
  }, [applyMemberships]);

  React.useEffect(() => {
    void refreshSession().finally(() => setLoading(false));
  }, [refreshSession]);

  const setActiveOrgId = React.useCallback((orgId: string) => {
    setActiveOrgIdState(orgId);
    window.localStorage.setItem("meetmind_org_id", orgId);
  }, []);

  const login = React.useCallback(
    async (email: string, password: string) => {
      const resp = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ email, password }),
      });
      if (!resp.ok) {
        const err = (await resp.json()) as { error?: { message?: string } };
        throw new Error(err.error?.message ?? "Invalid credentials");
      }
      const data = (await resp.json()) as { user: UserProfile; access_token: string };
      setAccessToken(data.access_token);
      setUser(data.user);
      const meResp = await fetch("/api/backend/api/v1/auth/me", {
        headers: { Authorization: `Bearer ${data.access_token}` },
      });
      if (meResp.ok) {
        const me = (await meResp.json()) as { memberships: MembershipSummary[] };
        applyMemberships(me.memberships);
      }
    },
    [applyMemberships],
  );

  const register = React.useCallback(async (email: string, fullName: string, password: string) => {
    const resp = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ email, full_name: fullName, password }),
    });
    if (!resp.ok) {
      const err = (await resp.json()) as { error?: { message?: string } };
      throw new Error(err.error?.message ?? "Registration failed");
    }
    const data = (await resp.json()) as { user: UserProfile; access_token: string };
    setAccessToken(data.access_token);
    setUser(data.user);
    setMemberships([]);
    setActiveOrgIdState(null);
  }, []);

  const logout = React.useCallback(async () => {
    const token = getAccessToken();
    await fetch("/api/auth/logout", {
      method: "POST",
      credentials: "include",
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    });
    setAccessToken(null);
    setUser(null);
    setMemberships([]);
    setActiveOrgIdState(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        memberships,
        activeOrgId,
        loading,
        setActiveOrgId,
        refreshSession,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
