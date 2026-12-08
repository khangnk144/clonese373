import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { ApiError, AUTH_EXPIRED_EVENT } from '../../services/api-client';
import { authApi } from '../../services/auth-api';
import type { AuthUser, Role } from '../../services/auth-api';
import { LoginScreen } from './LoginScreen';

export interface AuthContextValue {
  user: AuthUser | null;
  role: Role | null;
  isAuthenticated: boolean;
  logout: () => Promise<void>;
  promptLogin: (notice?: string | null, onAuthenticated?: (user: AuthUser) => void) => void;
  closeLogin: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/** Auth state and login modal controls. Must be used inside <AuthGate>. */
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

export const AuthGate: React.FC<{ children: React.ReactNode; allowAnonymous?: boolean }> = ({
  children,
  allowAnonymous = false,
}) => {
  const [phase, setPhase] = useState<Phase>({ name: 'loading' });
  const [modalOpen, setModalOpen] = useState(false);
  const [modalNotice, setModalNotice] = useState<string | null>(null);
  const onAuthRef = useRef<((user: AuthUser) => void) | undefined>(undefined);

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
    const onExpired = () => {
      setPhase((p) => {
        if (p.name === 'ready') {
          if (allowAnonymous) {
            setModalNotice(EXPIRED);
            setModalOpen(true);
          }
          return { name: 'anonymous', notice: EXPIRED };
        }
        return p;
      });
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, [allowAnonymous]);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      /* the cookie is cleared server-side when reachable; either way we leave the app */
    }
    setModalOpen(false);
    setModalNotice(null);
    onAuthRef.current = undefined;
    setPhase({ name: 'anonymous', notice: null });
  }, []);

  const promptLogin = useCallback((notice?: string | null, onAuthenticated?: (user: AuthUser) => void) => {
    setModalNotice(notice ?? null);
    onAuthRef.current = onAuthenticated;
    setModalOpen(true);
  }, []);

  const closeLogin = useCallback(() => {
    setModalOpen(false);
    onAuthRef.current = undefined;
  }, []);

  const handleLoggedIn = useCallback((user: AuthUser) => {
    setPhase({ name: 'ready', user });
    setModalOpen(false);
    setModalNotice(null);
    const cb = onAuthRef.current;
    onAuthRef.current = undefined;
    cb?.(user);
  }, []);

  const value = useMemo<AuthContextValue | null>(
    () =>
      phase.name === 'ready'
        ? { user: phase.user, role: phase.user.role, isAuthenticated: true, logout, promptLogin, closeLogin }
        : phase.name === 'anonymous' && allowAnonymous
          ? { user: null, role: null, isAuthenticated: false, logout, promptLogin, closeLogin }
          : null,
    [phase, allowAnonymous, logout, promptLogin, closeLogin]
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

  if (phase.name === 'anonymous' && !allowAnonymous) {
    return <LoginScreen notice={phase.notice} onLoggedIn={handleLoggedIn} />;
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
      {modalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-xs"
        >
          <LoginScreen embedded notice={modalNotice} onClose={closeLogin} onLoggedIn={handleLoggedIn} />
        </div>
      )}
    </AuthContext.Provider>
  );
};
