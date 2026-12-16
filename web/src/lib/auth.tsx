import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, SESSION_EXPIRED, type Me } from "./api";

export type SignupForm = { username: string; password: string; email: string; agree_terms: boolean };

type AuthState = {
  user: Me | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  signup: (form: SignupForm) => Promise<void>;
  setUser: (user: Me | null) => void;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
};

/** 같은 기기에서 다른 사람이 로그인하면 앞사람이 남긴 화면 입력값(관심 종목 이름, 금액 등)을 지움 */
function forgetOthers(id: number) {
  try {
    if (localStorage.getItem("lt-user") === String(id)) return;
    if (localStorage.getItem("lt-user") !== null) Object.keys(localStorage).filter((k) => k.startsWith("lt:")).forEach((k) => localStorage.removeItem(k));
    localStorage.setItem("lt-user", String(id));
  } catch { /* 저장 공간 사용 불가 */ }
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setState] = useState<Me | null>(null);
  const setUser = useCallback((u: Me | null) => { if (u) forgetOthers(u.id); setState(u); }, []);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(() => api<Me>("/auth/me").then(setUser).catch(() => setUser(null)), [setUser]);
  useEffect(() => {
    const h = () => setUser(null);
    window.addEventListener(SESSION_EXPIRED, h);
    return () => window.removeEventListener(SESSION_EXPIRED, h);
  }, [setUser]);
  useEffect(() => { refresh().finally(() => setLoading(false)); }, [refresh]);

  const login = async (username: string, password: string) => {
    setUser(await api<Me>("/auth/login", { method: "POST", json: { username, password } }));
  };
  const signup = async (form: SignupForm) => {
    setUser(await api<Me>("/auth/signup", { method: "POST", json: form }));
  };
  const logout = async () => {
    await api("/auth/logout", { method: "POST" });
    setUser(null);
  };
  return <Ctx.Provider value={{ user, loading, login, signup, logout, setUser, refresh }}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const v = useContext(Ctx);
  if (!v) throw new Error("AuthProvider 밖에서 useAuth 사용");
  return v;
}
