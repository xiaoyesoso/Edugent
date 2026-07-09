import { useEffect, useState } from "react";

export type UserRole = "student" | "teacher";

export interface AuthUser {
  id: number;
  username: string;
  role: UserRole;
}

const TOKEN_KEY = "deepagents_token";
const USER_KEY = "deepagents_user";

export function useAuth() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const raw = localStorage.getItem(USER_KEY);
    if (raw) {
      try {
        setUser(JSON.parse(raw));
      } catch {}
    }
    setLoading(false);
  }, []);

  const token = () => localStorage.getItem(TOKEN_KEY);

  const login = async (username: string, password: string): Promise<{ ok: boolean; error?: string; role?: UserRole }> => {
    try {
      const res = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        return { ok: false, error: data.detail || "登录失败" };
      }
      const data = (await res.json()) as { access_token: string };
      localStorage.setItem(TOKEN_KEY, data.access_token);
      const meRes = await fetch("/api/v1/auth/me", {
        headers: { Authorization: `Bearer ${data.access_token}` },
      });
      if (!meRes.ok) {
        return { ok: false, error: "获取用户信息失败" };
      }
      const me = (await meRes.json()) as AuthUser;
      localStorage.setItem(USER_KEY, JSON.stringify(me));
      setUser(me);
      return { ok: true, role: me.role };
    } catch (e) {
      return { ok: false, error: e instanceof Error ? e.message : "网络错误" };
    }
  };

  const register = async (
    username: string,
    password: string,
    role: UserRole,
  ): Promise<{ ok: boolean; error?: string }> => {
    try {
      const res = await fetch("/api/v1/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password, role }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        return { ok: false, error: data.detail || "注册失败" };
      }
      return { ok: true };
    } catch (e) {
      return { ok: false, error: e instanceof Error ? e.message : "网络错误" };
    }
  };

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setUser(null);
  };

  return { user, loading, token, login, register, logout };
}
