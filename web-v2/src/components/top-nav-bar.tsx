import React, { useRef } from 'react';
import { Heart, Mic } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';
import { useAuth } from '@legacy/components/auth/AuthGate';
import { useNav } from '../navigation/use-nav';
import type { SessionView } from '@legacy/types';
import { NAV_FOCUS_RING as FOCUS_RING, navTopItemClass } from '../navigation/nav-top-item-styles';
import { useNavDropdownState } from '../navigation/use-nav-dropdown-state';
import { AccountBadge } from './account-badge';
import { ExamSessionControls } from './exam-session-controls';
import { MobileNavMenu } from './mobile-nav-menu';
import { NavDropdownMenu } from './nav-dropdown-menu';

interface TopNavBarProps {
  currentUsecase: UsecaseId;
  /** An agent step is in flight: navigation is locked (same as v1). */
  busy: boolean;
  onSelect: (id: UsecaseId) => void;
  onOpenAccount?: () => void;
  /** Set only while a Speaking exam is open: its controls replace the CTA in the sticky row. */
  examSession: SessionView | null;
  onExit: () => void;
  onRefresh: () => Promise<void>;
}

export const TopNavBar: React.FC<TopNavBarProps> = ({
  currentUsecase,
  busy,
  onSelect,
  onOpenAccount,
  examSession,
  onExit,
  onRefresh,
}) => {
  const { role } = useAuth();
  const { groups } = useNav();
  const desktopNavRef = useRef<HTMLElement>(null);
  const dropdown = useNavDropdownState(desktopNavRef, currentUsecase, busy);

  // Single sticky 64px row at every width: v1's exam sidebar is `lg:sticky lg:top-20`, so nothing may stack under it.
  // During a Speaking exam the 6 entries + session controls don't fit the 1104px row (worse with fallback fonts or
  // zoom), so the exam uses the hamburger menu at every width.
  const compact = examSession !== null;
  // Dropdown panels live inside this z-30 header, so page overlays (modals z-50, exam overlays above) still cover them.
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-surface">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
        <button
          type="button"
          onClick={() => onSelect('home')}
          disabled={busy}
          aria-label="Về trang chủ CozySpeak"
          className={`flex shrink-0 items-center gap-2.5 rounded-full disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS_RING}`}
        >
          <span
            aria-hidden="true"
            className="flex h-9 w-9 items-center justify-center rounded-xl bg-blush-600 text-white"
          >
            <Heart className="h-5 w-5" />
          </span>
          <span className={`font-display text-xl font-extrabold text-ink ${examSession ? 'max-sm:hidden' : ''}`}>
            CozySpeak
          </span>
        </button>

        <nav ref={desktopNavRef} aria-label="Điều hướng chính" className={compact ? 'hidden' : 'hidden lg:block'}>
          <ul className="flex items-center gap-0.5 xl:gap-1">
            {/* The logo already goes home, so "Trang chủ" is left to the mobile menu and breadcrumb. */}
            {groups.filter((g) => g.id !== 'home').map((group, index, shown) => {
              if (group.items.length > 1) {
                return (
                  <NavDropdownMenu
                    key={group.id}
                    group={group}
                    currentUsecase={currentUsecase}
                    busy={busy}
                    dropdown={dropdown}
                    onSelect={onSelect}
                    alignEnd={index === shown.length - 1}
                  />
                );
              }
              const { id } = group.items[0];
              const active = id === currentUsecase;
              return (
                <li key={group.id} className="shrink-0">
                  <button
                    type="button"
                    onClick={() => onSelect(id)}
                    disabled={busy}
                    aria-current={active ? 'page' : undefined}
                    className={navTopItemClass(active)}
                  >
                    {group.label}
                    {active && (
                      <span aria-hidden="true" className="absolute inset-x-3 -bottom-[14px] h-0.5 rounded-full bg-blush-600" />
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="flex shrink-0 items-center gap-2">
          {examSession ? (
            <ExamSessionControls session={examSession} busy={busy} onExit={onExit} onRefresh={onRefresh} />
          ) : (
            role === 'learner' && (
              <button
                type="button"
                onClick={() => onSelect('uc03-speaking')}
                disabled={busy}
                className={`hidden shrink-0 items-center gap-2 rounded-xl bg-blush-600 px-5 py-2.5 text-sm font-bold text-white transition-colors hover:bg-blush-700 disabled:cursor-not-allowed disabled:opacity-60 sm:inline-flex lg:hidden 2xl:inline-flex ${FOCUS_RING}`}
              >
                <Mic className="h-4 w-4" aria-hidden="true" />
                Luyện Speaking
              </button>
            )
          )}
          {!compact && <AccountBadge variant="bar" busy={busy} onOpenAccount={onOpenAccount} />}
          <MobileNavMenu currentUsecase={currentUsecase} busy={busy} onSelect={onSelect} onOpenAccount={onOpenAccount} allWidths={compact} />
        </div>
      </div>
    </header>
  );
};
