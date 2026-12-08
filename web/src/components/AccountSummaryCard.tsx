import React from 'react';
import { useAuth } from './auth/AuthGate';

interface AccountSummaryCardProps {
  description: string;
  actionLabel: string;
  onActionClick: () => void;
}

export const AccountSummaryCard: React.FC<AccountSummaryCardProps> = ({
  description,
  actionLabel,
  onActionClick,
}) => {
  const { user } = useAuth();
  if (!user) return null;
  const accountInitial = (user.display_name || user.username).trim().charAt(0).toUpperCase();

  return (
    <aside aria-label="Tài khoản của tôi" className="rounded-2xl border border-[#F3E3E3] bg-white p-3 text-center shadow-sm">
      <div aria-hidden="true" className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-[#F3E3E3] bg-[#FFF5F8] font-display text-lg font-bold text-[#C73C78]">
        {accountInitial}
      </div>
      <p className="mt-1.5 truncate text-sm font-semibold text-[#45303F]">{user.username}</p>
      <p className="mt-1 text-xs italic text-[#75606F]">{description}</p>
      <button
        type="button"
        onClick={onActionClick}
        className="mt-2 w-full cursor-pointer rounded-full border border-[#C73C78] px-3 py-1 text-xs font-semibold text-[#45303F] transition-colors hover:bg-[#FFF5F8]"
      >
        {actionLabel}
      </button>
    </aside>
  );
};
