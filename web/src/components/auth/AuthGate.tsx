import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { ApiError, AUTH_EXPIRED_EVENT } from '../../services/api-client';
import { authApi } from '../../services/auth-api';
import type { AuthUser, Role } from '../../services/auth-api';
import { LoginScreen } from './LoginScreen';

interface AuthContextValue {
  user: AuthUser;
  role: Role;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/** The logged-in account. Only valid below <AuthGate>, which renders children after login. */
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthGate>');
  return ctx;
}

type Phase =
  | { name: 'loading' }
  | { name: 'anonymous'; notice: string | null }
  | { name: 'ready'; user: AuthUser }
  | { name: 'unreachable'; message: string };

const EXPIRED = 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.';

export const AuthGate: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [phase, setPhase] = useState<Phase>({ name: 'loading' });

  const load = useCallback(() => {
    setPhase({ name: 'loading' });
    authApi
      .me()
      .then((user) => setPhase({ name: 'ready', user }))
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) setPhase({ name: 'anonymous', notice: null });
        else setPhase({ name: 'unreachable', message: err instanceof ApiError ? err.detail : 'Lỗi không xác định.' });
      });
  }, []);

  useEffect(load, [load]);

  // request() fires this on any 401 outside /api/auth: the session expired or was revoked.
  useEffect(() => {
    const onExpired = () => setPhase((p) => (p.name === 'ready' ? { name: 'anonymous', notice: EXPIRED } : p));
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      /* the cookie is cleared server-side when reachable; either way we leave the app */
    }
    setPhase({ name: 'anonymous', notice: null });
  }, []);

  const value = useMemo<AuthContextValue | null>(
    () => (phase.name === 'ready' ? { user: phase.user, role: phase.user.role, logout } : null),
    [phase, logout]
  );

  if (phase.name === 'loading') {
    return (
      <div role="status" className="flex min-h-screen items-center justify-center bg-[#FFF5F9] text-sm text-[#8B6275]">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
        Đang kiểm tra phiên đăng nhập…
      </div>
    );
  }

  if (phase.name === 'unreachable') {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[#FFF5F9] px-4 text-center text-[#5B2B3F]">
        <p role="alert" className="max-w-md text-sm">
          {phase.message}
        </p>
        <button
          type="button"
          onClick={load}
          className="cursor-pointer rounded-xl bg-[#FF6FA5] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#E04A86]"
        >
          Thử lại
        </button>
      </div>
    );
  }

  if (phase.name === 'anonymous') {
    return <LoginScreen notice={phase.notice} onLoggedIn={(user) => setPhase({ name: 'ready', user })} />;
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
