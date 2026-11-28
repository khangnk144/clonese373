import React from 'react';
import { LogOut } from 'lucide-react';
import { useAuth } from '@legacy/components/auth/AuthGate';
import type { Role } from '@legacy/services/auth-api';
import { NAV_FOCUS_RING } from '../navigation/nav-top-item-styles';

export const ROLE_LABEL: Record<Role, string> = { learner: 'Học viên', teacher: 'Giáo viên' };

const CHIP: Record<Role, string> = {
  learner: 'bg-blush-100 text-blush-700',
  teacher: 'bg-lavender-100 text-ink',
};

export const RoleChip: React.FC<{ role: Role }> = ({ role }) => (
  <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold ${CHIP[role]}`}>{ROLE_LABEL[role]}</span>
);

interface AccountBadgeProps {
  /** An agent step is in flight: signing out is locked like navigation. */
  busy: boolean;
  /** `bar`: compact, in the top row. `panel`: full width block inside the mobile menu. */
  variant: 'bar' | 'panel';
  /** Called after the click, before the sign-out request (e.g. to close a menu). */
  onBeforeLogout?: () => void;
}

// The only place that shows who is signed in and offers "Đăng xuất". Account data never leaves AuthGate's context.
export const AccountBadge: React.FC<AccountBadgeProps> = ({ busy, variant, onBeforeLogout }) => {
  const { user, role, logout } = useAuth();
  const signOut = () => {
    onBeforeLogout?.();
    void logout();
  };
  const button = (
    <button
      type="button"
      onClick={signOut}
      disabled={busy}
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1.5 text-sm font-semibold text-ink-soft transition-colors hover:bg-cream-100 hover:text-ink disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING}`}
    >
      <LogOut className="h-4 w-4" aria-hidden="true" />
      Đăng xuất
    </button>
  );

  if (variant === 'panel') {
    return (
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-3 border-t border-line px-4 py-3 sm:px-6">
        <span className="min-w-0 flex-1 truncate text-sm font-bold text-ink">{user.display_name}</span>
        <RoleChip role={role} />
        {button}
      </div>
    );
  }

  return (
    <div className="hidden items-center gap-2 lg:flex">
      <span title={user.display_name} className="hidden max-w-[9rem] truncate text-sm font-semibold text-ink xl:block">
        {user.display_name}
      </span>
      <RoleChip role={role} />
      {button}
    </div>
  );
};
