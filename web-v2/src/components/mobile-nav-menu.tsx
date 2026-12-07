import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, Menu, X } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';
import { useNav } from '../navigation/use-nav';
import { AccountBadge } from './account-badge';
import { TONE_STYLES } from '../navigation/tone-styles';
import { NAV_FOCUS_RING } from '../navigation/nav-top-item-styles';

interface MobileNavMenuProps {
  currentUsecase: UsecaseId;
  busy: boolean;
  onSelect: (id: UsecaseId) => void;
  onOpenAccount?: () => void;
  /** Show at every width (Speaking exam mode), not only below lg. */
  allWidths?: boolean;
}

const PANEL_ID = 'mobile-nav-panel';
const ROW = `flex min-h-12 w-full items-center gap-3 rounded-2xl px-4 text-left text-base font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING}`;
const rowState = (active: boolean) => (active ? 'bg-blush-50 text-blush-600' : 'text-ink hover:bg-cream-100');

// Below lg (or always, in exam mode): hamburger → full-width panel under the 64px row; multi-item groups are accordions.
// No wrapper is positioned, so `absolute top-full` anchors the panel to the sticky header (keeps its z-30 layer).
export const MobileNavMenu: React.FC<MobileNavMenuProps> = ({ currentUsecase, busy, onSelect, onOpenAccount, allWidths = false }) => {
  const { groups, groupOfItem } = useNav();
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const rootRef = useRef<HTMLElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);

  useEffect(() => setOpen(false), [currentUsecase]);
  useEffect(() => {
    if (busy) setOpen(false);
  }, [busy]);

  // The page behind must not scroll while the menu covers it.
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      setOpen(false);
      toggleRef.current?.focus();
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  const toggleMenu = () => {
    // Opening shows the current page's group already expanded.
    if (!open) setExpanded(groupOfItem(currentUsecase).id);
    setOpen(!open);
  };

  const select = (id: UsecaseId) => {
    setOpen(false);
    toggleRef.current?.focus();
    onSelect(id);
  };

  // Tabbing out closes it. A null relatedTarget (e.g. Safari mouse click) is left to the pointerdown handler.
  const handleBlur = (e: React.FocusEvent<HTMLElement>) => {
    const next = e.relatedTarget as Node | null;
    if (open && next && !e.currentTarget.contains(next)) setOpen(false);
  };

  return (
    <nav
      ref={rootRef}
      aria-label="Điều hướng chính (di động)"
      className={allWidths ? '' : 'lg:hidden'}
      onBlur={handleBlur}
    >
      <button
        ref={toggleRef}
        type="button"
        onClick={toggleMenu}
        disabled={busy}
        aria-expanded={open}
        aria-controls={PANEL_ID}
        aria-label={open ? 'Đóng menu' : 'Mở menu'}
        className={`flex h-11 w-11 items-center justify-center rounded-full border border-line bg-surface text-ink transition-colors hover:bg-cream-100 disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING}`}
      >
        {open ? <X className="h-5 w-5" aria-hidden="true" /> : <Menu className="h-5 w-5" aria-hidden="true" />}
      </button>

      {/* Dim backdrop: it is inside this nav, so it closes the menu itself (click, not pointerdown, to avoid a ghost tap). */}
      {open && <div aria-hidden="true" onClick={() => setOpen(false)} className="fixed inset-x-0 bottom-0 top-16 bg-ink/20" />}

      <div
        id={PANEL_ID}
        hidden={!open}
        className="absolute inset-x-0 top-full max-h-[calc(100dvh-4rem)] overflow-y-auto overscroll-contain border-b border-line bg-surface shadow-[0_12px_32px_rgba(69,48,63,0.12)]"
      >
        <ul className="mx-auto max-w-6xl space-y-1 px-3 py-3 sm:px-5">
          {groups.map((group) => {
            const active = group.items.some((i) => i.id === currentUsecase);
            if (group.items.length === 1) {
              const only = group.items[0];
              return (
                <li key={group.id}>
                  <button
                    type="button"
                    onClick={() => select(only.id)}
                    disabled={busy}
                    aria-current={active ? 'page' : undefined}
                    className={`${ROW} ${rowState(active)}`}
                  >
                    {group.label}
                  </button>
                </li>
              );
            }
            const isExpanded = expanded === group.id;
            const listId = `mobile-nav-${group.id}`;
            return (
              <li key={group.id}>
                <button
                  type="button"
                  onClick={() => setExpanded(isExpanded ? null : group.id)}
                  aria-expanded={isExpanded}
                  aria-controls={listId}
                  className={`${ROW} justify-between ${rowState(active)}`}
                >
                  {group.label}
                  <ChevronDown
                    aria-hidden="true"
                    className={`h-5 w-5 motion-safe:transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                  />
                </button>
                <ul id={listId} hidden={!isExpanded} className="mt-1 space-y-1 pb-1 pl-4">
                  {group.items.map(({ id, label, icon: Icon, badge }) => {
                    const current = id === currentUsecase;
                    return (
                      <li key={id}>
                        <button
                          type="button"
                          onClick={() => select(id)}
                          disabled={busy}
                          aria-current={current ? 'page' : undefined}
                          className={`${ROW} py-2 ${rowState(current)}`}
                        >
                          <span
                            className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${TONE_STYLES[group.tone].bubble}`}
                          >
                            <Icon className="h-5 w-5" aria-hidden="true" />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block text-sm font-bold">{label}</span>
                            {badge && <span className="block text-xs font-normal text-ink-soft">{badge}</span>}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </li>
            );
          })}
        </ul>
        <AccountBadge variant="panel" busy={busy} onBeforeLogout={() => setOpen(false)} onOpenAccount={onOpenAccount} />
      </div>
    </nav>
  );
};
