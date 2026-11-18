import React, { useEffect, useRef } from 'react';
import { Mic } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';
import { NAV_GROUPS, firstItemOf, groupOfItem } from '../navigation/nav-items';
import type { NavGroup } from '../navigation/nav-items';
import type { SessionView } from '@legacy/types';
import { ExamSessionControls } from './exam-session-controls';
import { SubTabStrip } from './sub-tab-strip';

interface TopNavBarProps {
  currentUsecase: UsecaseId;
  /** An agent step is in flight: navigation is locked (same as v1). */
  busy: boolean;
  onSelect: (id: UsecaseId) => void;
  /** Set only while a Speaking exam is open: its controls replace the CTA in the sticky row. */
  examSession: SessionView | null;
  onExit: () => void;
  onRefresh: () => Promise<void>;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2';

interface TabsProps {
  activeGroup: NavGroup;
  busy: boolean;
  onSelect: (id: UsecaseId) => void;
  className: string;
}

const GroupTabs: React.FC<TabsProps> = ({ activeGroup, busy, onSelect, className }) => (
  <ul className={className}>
    {NAV_GROUPS.map((group) => {
      const active = group.id === activeGroup.id;
      return (
        <li key={group.id} className="shrink-0">
          <button
            type="button"
            onClick={() => onSelect(firstItemOf(group))}
            disabled={busy}
            aria-current={active ? 'page' : undefined}
            className={`relative whitespace-nowrap rounded-full px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS_RING} ${
              active ? 'bg-blush-50 text-blush-600' : 'text-ink-soft hover:bg-cream-100 hover:text-ink'
            }`}
          >
            {group.label}
            {active && (
              <span aria-hidden="true" className="absolute inset-x-4 -bottom-0.5 h-[3px] rounded-full bg-blush-500" />
            )}
          </button>
        </li>
      );
    })}
  </ul>
);

export const TopNavBar: React.FC<TopNavBarProps> = ({
  currentUsecase,
  busy,
  onSelect,
  examSession,
  onExit,
  onRefresh,
}) => {
  const scrollRowRef = useRef<HTMLElement>(null);
  const activeGroup = groupOfItem(currentUsecase);

  // Keep the active tab visible in the scrollable mobile row.
  useEffect(() => {
    const active = scrollRowRef.current?.querySelector<HTMLElement>('[aria-current="page"]');
    active?.scrollIntoView({ inline: 'center', block: 'nearest' });
  }, [activeGroup.id]);

  // The sub-tab strip sits outside the sticky header on purpose: v1's exam sidebar is `lg:sticky lg:top-20`,
  // so the sticky part at lg+ must stay a single 64px row (+1px border).
  return (
    <>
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
            className="relative flex h-10 w-10 items-center justify-center rounded-full bg-blush-100 text-xl"
          >
            🎀
            <span className="absolute -right-1 -top-1 text-[10px] leading-none text-blush-500">♡</span>
          </span>
          <span className={`font-display text-xl font-extrabold text-ink ${examSession ? 'max-sm:hidden' : ''}`}>
            CozySpeak
          </span>
        </button>

        <nav aria-label="Điều hướng chính" className="hidden lg:block">
          <GroupTabs
            activeGroup={activeGroup}
            busy={busy}
            onSelect={onSelect}
            className="flex items-center gap-1"
          />
        </nav>

        {examSession ? (
          <ExamSessionControls session={examSession} busy={busy} onExit={onExit} onRefresh={onRefresh} />
        ) : (
        <button
          type="button"
          onClick={() => onSelect('uc03-speaking')}
          disabled={busy}
          className={`hidden shrink-0 items-center gap-2 rounded-full bg-blush-600 px-5 py-2.5 text-sm font-bold text-white shadow-[0_4px_14px_rgba(199,60,120,0.25)] transition-colors hover:bg-blush-700 disabled:cursor-not-allowed disabled:opacity-60 sm:inline-flex ${FOCUS_RING}`}
        >
          <Mic className="h-4 w-4" aria-hidden="true" />
          Luyện Speaking
        </button>
        )}
      </div>

      <nav
        aria-label="Điều hướng chính (di động)"
        ref={scrollRowRef}
        className="overflow-x-auto border-t border-line px-4 py-2 [scrollbar-width:none] sm:px-6 lg:hidden [&::-webkit-scrollbar]:hidden"
      >
        <GroupTabs
          activeGroup={activeGroup}
          busy={busy}
          onSelect={onSelect}
          className="flex w-max items-center gap-1"
        />
      </nav>

    </header>
    <SubTabStrip group={activeGroup} currentUsecase={currentUsecase} busy={busy} onSelect={onSelect} />
    </>
  );
};
