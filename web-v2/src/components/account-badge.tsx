import React, { useEffect, useState } from 'react';
import { LogIn, LogOut } from 'lucide-react';
import { useAuth } from '@legacy/components/auth/AuthGate';
import type { Role } from '@legacy/services/auth-api';
import { NAV_FOCUS_RING } from '../navigation/nav-top-item-styles';
import { loadProfileMedia, PROFILE_MEDIA_EVENT, type ProfileMedia } from './profile-media';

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
  /** Opens the account profile & results page when clicking the avatar/name. */
  onOpenAccount?: () => void;
}

// The only place that shows who is signed in and offers "Đăng xuất". Account data never leaves AuthGate's context.
export const AccountBadge: React.FC<AccountBadgeProps> = ({ busy, variant, onBeforeLogout, onOpenAccount }) => {
  const { user, role, logout, promptLogin } = useAuth();
  const [avatarUrl, setAvatarUrl] = useState<string | undefined>(() =>
    user ? loadProfileMedia(user.user_id).avatarUrl : undefined
  );

  useEffect(() => {
    if (!user) {
      setAvatarUrl(undefined);
      return;
    }
    setAvatarUrl(loadProfileMedia(user.user_id).avatarUrl);
    const onMedia = (e: Event) => {
      const detail = (e as CustomEvent<{ userId: string; media: ProfileMedia }>).detail;
      if (detail?.userId === user.user_id) setAvatarUrl(detail.media.avatarUrl);
    };
    window.addEventListener(PROFILE_MEDIA_EVENT, onMedia);
    return () => window.removeEventListener(PROFILE_MEDIA_EVENT, onMedia);
  }, [user]);

  if (!user || !role) {
    const loginBtn = (
      <button
        type="button"
        onClick={() => {
          onBeforeLogout?.();
          promptLogin();
        }}
        disabled={busy}
        className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border border-blush-200 bg-blush-50 px-3.5 py-1.5 text-sm font-semibold text-blush-700 transition-colors hover:bg-blush-100 disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING}`}
      >
        <LogIn className="h-4 w-4" aria-hidden="true" />
        Đăng nhập
      </button>
    );
    if (variant === 'panel') {
      return (
        <div className="mx-auto flex max-w-6xl items-center justify-end border-t border-line px-4 py-3 sm:px-6">
          {loginBtn}
        </div>
      );
    }
    return <div className="hidden items-center border-l border-line pl-3 lg:flex">{loginBtn}</div>;
  }
  const signOut = () => {
    onBeforeLogout?.();
    void logout();
  };
  const openProfile = () => {
    onBeforeLogout?.();
    onOpenAccount?.();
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
        <button
          type="button"
          onClick={openProfile}
          disabled={busy}
          className={`flex min-w-0 flex-1 items-center gap-2 rounded-lg text-left hover:text-blush-700 disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING}`}
        >
          <span className="min-w-0 truncate text-sm font-bold text-ink">{user.display_name}</span>
          <RoleChip role={role} />
        </button>
        {button}
      </div>
    );
  }

  // Bar: initial avatar + name over role (clickable to open account results), icon-only sign-out.
  const initial = user.display_name.trim().split(/\s+/).pop()?.charAt(0).toUpperCase() ?? '?';
  return (
    <div className="hidden items-center gap-2 border-l border-line pl-3 lg:flex">
      <button
        type="button"
        onClick={openProfile}
        disabled={busy}
        title="Xem hồ sơ & kết quả luyện thi"
        className={`flex items-center gap-2.5 rounded-xl px-1.5 py-1 text-left transition-colors hover:bg-cream-100 disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING}`}
      >
        <span aria-hidden="true" className="flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-full bg-blush-50 text-sm font-semibold text-blush-700">
          {avatarUrl ? (
            <img src={avatarUrl} alt="" className="h-full w-full object-cover" />
          ) : (
            initial
          )}
        </span>
        <span className="min-w-0 leading-tight">
          <span title={user.display_name} className="block max-w-[9rem] truncate text-sm font-medium text-ink xl:max-w-[11rem]">
            {user.display_name}
          </span>
          <span className="block text-xs text-ink-soft">{ROLE_LABEL[role]}</span>
        </span>
      </button>
      <button
        type="button"
        onClick={signOut}
        disabled={busy}
        aria-label="Đăng xuất"
        title="Đăng xuất"
        className={`flex h-8 w-8 items-center justify-center rounded-lg text-ink-soft transition-colors hover:bg-cream-100 hover:text-ink disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING}`}
      >
        <LogOut className="h-4 w-4" aria-hidden="true" />
      </button>
    </div>
  );
};
