import React, { useEffect, useRef } from 'react';
import type { UsecaseId } from '@legacy/types/usecases';
import type { NavGroup } from '../navigation/nav-items';
import { TONE_STYLES } from '../navigation/tone-styles';

interface SubTabStripProps {
  group: NavGroup;
  currentUsecase: UsecaseId;
  busy: boolean;
  onSelect: (id: UsecaseId) => void;
}

// Only groups with several screens need a second level; single-item groups render nothing.
export const SubTabStrip: React.FC<SubTabStripProps> = ({ group, currentUsecase, busy, onSelect }) => {
  const navRef = useRef<HTMLElement>(null);

  // Keep the active pill visible when the strip overflows on narrow screens.
  useEffect(() => {
    navRef.current?.querySelector<HTMLElement>('[aria-current="page"]')?.scrollIntoView({ inline: 'center', block: 'nearest' });
  }, [currentUsecase]);

  if (group.items.length < 2) return null;
  const tone = TONE_STYLES[group.tone];
  return (
    <nav
      ref={navRef}
      aria-label={group.label}
      className="overflow-x-auto border-t border-line bg-surface [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      {/* Container aligns the pills with page content; the ul may overflow it so the nav scrolls on small screens. */}
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
      <ul className="flex w-max items-center gap-2 py-2.5">
        {group.items.map(({ id, label, icon: Icon }) => {
          const active = id === currentUsecase;
          return (
            <li key={id} className="shrink-0">
              <button
                type="button"
                onClick={() => onSelect(id)}
                disabled={busy}
                aria-current={active ? 'page' : undefined}
                className={`flex items-center gap-1.5 whitespace-nowrap rounded-full px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 ${
                  active ? 'bg-blush-600 text-white' : tone.pill
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {label}
              </button>
            </li>
          );
        })}
      </ul>
      </div>
    </nav>
  );
};
