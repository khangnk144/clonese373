import React, { useId, useState } from 'react';
import { Loader2, UserPlus } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { authApi } from '../../services/auth-api';
import type { AuthUser } from '../../services/auth-api';
import { validateRegister } from './registerRules';
import type { RegisterErrors, RegisterForm as Values } from './registerRules';

const FIELD =
  'w-full rounded-xl border border-[#FFCCD9] bg-[#FFF9FC] px-3.5 py-2.5 text-sm text-[#5B2B3F] placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-[#FF6FA5] disabled:opacity-60';

interface Props {
  onRegistered: (user: AuthUser) => void;
}

const EMPTY: Values = { displayName: '', username: '', password: '', confirm: '' };

/** Sign-up fields and submit button; the surrounding card lives in LoginScreen. */
export const RegisterForm: React.FC<Props> = ({ onRegistered }) => {
  const [values, setValues] = useState<Values>(EMPTY);
  const [touched, setTouched] = useState(false);
  const [serverErrors, setServerErrors] = useState<RegisterErrors>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const base = useId();

  const errors = { ...validateRegister(values), ...serverErrors };
  const show = (key: keyof Values) => (touched ? errors[key] : serverErrors[key]);

  const set = (key: keyof Values) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setValues((v) => ({ ...v, [key]: e.target.value }));
    setServerErrors((s) => ({ ...s, [key]: undefined }));
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setTouched(true);
    setGeneral(null);
    if (Object.keys(validateRegister(values)).length > 0) return;
    setLoading(true);
    try {
      onRegistered(await authApi.register(values.username.trim(), values.displayName.trim(), values.password));
    } catch (err) {
      const detail = err instanceof ApiError ? err.detail : 'Không tạo được tài khoản. Vui lòng thử lại.';
      const field = err instanceof ApiError && err.body ? (err.body as { field?: string }).field : undefined;
      if (err instanceof ApiError && err.status === 409) setServerErrors({ username: detail });
      else if (err instanceof ApiError && err.status === 422 && field === 'display_name') setServerErrors({ displayName: detail });
      else if (err instanceof ApiError && err.status === 422 && (field === 'username' || field === 'password'))
        setServerErrors({ [field]: detail });
      else setGeneral(detail);
      setLoading(false);
    }
  };

  const field = (key: keyof Values, label: string, props: React.InputHTMLAttributes<HTMLInputElement>) => {
    const id = `${base}-${key}`;
    const message = show(key);
    return (
      <div>
        <label htmlFor={id} className="mb-1 block text-xs font-bold">
          {label}
        </label>
        <input
          id={id}
          value={values[key]}
          onChange={set(key)}
          disabled={loading}
          aria-invalid={message ? true : undefined}
          aria-describedby={message ? `${id}-error` : undefined}
          className={FIELD}
          {...props}
        />
        {message && (
          <p id={`${id}-error`} className="mt-1 text-xs text-red-800">
            {message}
          </p>
        )}
      </div>
    );
  };

  return (
    <form onSubmit={submit} noValidate className="mt-5 space-y-4">
      {field('displayName', 'Họ và tên', { type: 'text', autoComplete: 'name', autoFocus: true, maxLength: 60 })}
      {field('username', 'Tên đăng nhập', {
        type: 'text',
        autoComplete: 'username',
        autoCapitalize: 'none',
        spellCheck: false,
        maxLength: 32,
      })}
      {field('password', 'Mật khẩu', { type: 'password', autoComplete: 'new-password', maxLength: 200 })}
      {field('confirm', 'Nhập lại mật khẩu', { type: 'password', autoComplete: 'new-password', maxLength: 200 })}

      <p className="text-xs text-[#8B6275]">Đây là tài khoản học viên, sẽ được xếp vào một lớp tự động.</p>

      {general && (
        <p role="alert" className="rounded-xl border border-[#FFB8C6] bg-[#FFF0F2] p-3 text-xs text-red-800">
          {general}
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
            Đang tạo tài khoản…
          </>
        ) : (
          <>
            <UserPlus className="h-4 w-4" aria-hidden="true" />
            Tạo tài khoản
          </>
        )}
      </button>
    </form>
  );
};
