import React, { useId, useRef, useState } from 'react';
import { Loader2, Lock, LogIn } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { authApi } from '../../services/auth-api';
import type { AuthUser } from '../../services/auth-api';

interface LoginScreenProps {
  onLoggedIn: (user: AuthUser) => void;
  /** Shown above the form, e.g. "Phiên đăng nhập đã hết hạn." */
  notice?: string | null;
}

type Problem = { kind: 'error' | 'locked'; message: string };

const FIELD =
  'w-full rounded-xl border border-[#FFCCD9] bg-[#FFF9FC] px-3.5 py-2.5 text-sm text-[#5B2B3F] placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-[#FF6FA5] disabled:opacity-60';

export const LoginScreen: React.FC<LoginScreenProps> = ({ onLoggedIn, notice }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const userId = useId();
  const passId = useId();
  const problemId = useId();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (!username.trim() || !password) {
      setProblem({ kind: 'error', message: 'Vui lòng nhập tên đăng nhập và mật khẩu.' });
      return;
    }
    setLoading(true);
    setProblem(null);
    try {
      onLoggedIn(await authApi.login(username.trim(), password));
    } catch (err) {
      setPassword('');
      if (err instanceof ApiError && err.status === 429) {
        setProblem({ kind: 'locked', message: err.detail });
      } else if (err instanceof ApiError && err.status === 401) {
        setProblem({ kind: 'error', message: err.detail });
        passwordRef.current?.focus();
      } else {
        setProblem({
          kind: 'error',
          message: err instanceof ApiError ? err.detail : 'Không đăng nhập được. Vui lòng thử lại.',
        });
      }
      setLoading(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#FFF5F9] px-4 py-10 text-[#5B2B3F]">
      <div className="w-full max-w-sm rounded-3xl border border-[#FFCCD9] bg-white p-7 shadow-sm">
        <div className="flex flex-col items-center text-center">
          <span aria-hidden="true" className="flex h-14 w-14 items-center justify-center rounded-full bg-[#FFEBF3] text-2xl">
            🎀
          </span>
          <h1 className="mt-3 text-xl font-extrabold">Đăng nhập luyện IELTS</h1>
          <p className="mt-1 text-xs text-[#8B6275]">Học viên và giáo viên dùng chung màn hình này.</p>
        </div>

        {notice && (
          <p role="status" className="mt-5 rounded-xl border border-[#FFE499] bg-[#FFFDF7] p-3 text-xs text-[#A66300]">
            {notice}
          </p>
        )}

        <form onSubmit={submit} noValidate className="mt-5 space-y-4" aria-describedby={problem ? problemId : undefined}>
          <div>
            <label htmlFor={userId} className="mb-1 block text-xs font-bold">
              Tên đăng nhập
            </label>
            <input
              id={userId}
              name="username"
              type="text"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              autoFocus
              required
              maxLength={64}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              disabled={loading}
              aria-invalid={problem?.kind === 'error' ? true : undefined}
              className={FIELD}
            />
          </div>
          <div>
            <label htmlFor={passId} className="mb-1 block text-xs font-bold">
              Mật khẩu
            </label>
            <input
              id={passId}
              ref={passwordRef}
              name="password"
              type="password"
              autoComplete="current-password"
              required
              maxLength={200}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading}
              aria-invalid={problem?.kind === 'error' ? true : undefined}
              className={FIELD}
            />
          </div>

          {problem && (
            <p
              id={problemId}
              role="alert"
              className={
                problem.kind === 'locked'
                  ? 'flex items-start gap-2 rounded-xl border border-[#FFE499] bg-[#FFFDF7] p-3 text-xs text-[#A66300]'
                  : 'rounded-xl border border-[#FFB8C6] bg-[#FFF0F2] p-3 text-xs text-red-800'
              }
            >
              {problem.kind === 'locked' && <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />}
              <span>{problem.message}</span>
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-[#FF6FA5] px-5 py-2.5 text-sm font-bold text-white shadow-sm transition-colors hover:bg-[#E04A86] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Đang đăng nhập…
              </>
            ) : (
              <>
                <LogIn className="h-4 w-4" aria-hidden="true" />
                Đăng nhập
              </>
            )}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-[#8B6275]">Tài khoản demo: xem README</p>
      </div>
    </main>
  );
};
