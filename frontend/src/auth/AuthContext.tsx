import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { auth, tokenStore, type Account, type Role, type Session } from "../api";
import { setUnauthorizedHandler } from "../api/client";

interface AuthValue {
  user: Account | null;
  ready: boolean;
  signIn: (email: string, password: string) => Promise<Account>;
  startSession: (session: Session) => Account;
  signOut: (reason?: string) => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export const homeFor = (role: Role) => (role === "seeker" ? "/seeker" : role === "company" ? "/company" : "/admin");

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Account | null>(null);
  const [ready, setReady] = useState(false);
  const navigate = useNavigate();

  const signOut = useCallback(
    (reason?: string) => {
      tokenStore.clear();
      setUser(null);
      navigate(reason ? `/signin?reason=${reason}` : "/signin", { replace: true });
    },
    [navigate],
  );

  const refresh = useCallback(async () => {
    if (!tokenStore.get()) {
      setUser(null);
      return;
    }
    try {
      setUser(await auth.me());
    } catch {
      tokenStore.clear();
      setUser(null);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => signOut("expired"));
    void refresh().finally(() => setReady(true));
  }, [refresh, signOut]);

  const startSession = useCallback((session: Session) => {
    tokenStore.set(session.access_token);
    setUser(session.user);
    return session.user;
  }, []);

  const signIn = useCallback(async (email: string, password: string) => startSession(await auth.login(email, password)), [startSession]);

  const value = useMemo(() => ({ user, ready, signIn, startSession, signOut, refresh }), [user, ready, signIn, startSession, signOut, refresh]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
