import React, { useEffect, useRef, useState } from 'react';
import { Check, ChevronDown } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';
import type { NavGroup } from '../navigation/nav-items';
import { TONE_STYLES } from '../navigation/tone-styles';
import { navPanelId } from '../navigation/use-nav-dropdown-state';
import type { NavDropdownState } from '../navigation/use-nav-dropdown-state';
import { navTopItemClass } from '../navigation/nav-top-item-styles';

interface NavDropdownMenuProps {
  group: NavGroup;
  currentUsecase: UsecaseId;
  busy: boolean;
  dropdown: NavDropdownState;
  onSelect: (id: UsecaseId) => void;
  /** Right-align the panel to the trigger (last entry, so it never runs past the viewport). Default: centred. */
  alignEnd?: boolean;
}

const ITEM_FOCUS_RING = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blush-600';

// WAI-ARIA disclosure navigation: a button (aria-expanded/aria-controls) that shows a plain list of nav buttons.
// Hover opens it for mouse/pen users; touch and keyboard use click. The transparent pt-4 above the card is the hover
// bridge: it belongs to this <li>, so moving the pointer from the trigger into the card never fires pointerleave.
export const NavDropdownMenu: React.FC<NavDropdownMenuProps> = ({
  group,
  currentUsecase,
  busy,
  dropdown,
  onSelect,
  alignEnd = false,
}) => {
  const open = dropdown.openId === group.id;
  const panelId = navPanelId(group.id);
  const active = group.items.some((i) => i.id === currentUsecase);
  const tone = TONE_STYLES[group.tone];
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const [focusTarget, setFocusTarget] = useState<'first' | 'last' | null>(null);

  const itemButtons = () => Array.from(listRef.current?.querySelectorAll<HTMLButtonElement>('button') ?? []);

  // Focus moves only after the panel is visible (visibility:hidden elements cannot take focus).
  useEffect(() => {
    if (!open || !focusTarget) return;
    const items = itemButtons();
    (focusTarget === 'first' ? items[0] : items[items.length - 1])?.focus();
    setFocusTarget(null);
  }, [open, focusTarget]);

  const openFromKeyboard = (target: 'first' | 'last') => {
    dropdown.open(group.id, 'keyboard');
    setFocusTarget(target);
  };

  // detail === 0 → activated by Enter/Space, not by a pointer.
  const handleTriggerClick = (e: React.MouseEvent) => {
    if (e.detail !== 0) dropdown.toggleByClick(group.id);
    else if (open) dropdown.close();
    else openFromKeyboard('first');
  };

  const handleTriggerKeyDown = (e: React.KeyboardEvent) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    openFromKeyboard(e.key === 'ArrowDown' ? 'first' : 'last');
  };

  const handleListKeyDown = (e: React.KeyboardEvent) => {
    const items = itemButtons();
    const index = items.indexOf(document.activeElement as HTMLButtonElement);
    const next = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: items.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    items[(next + items.length) % items.length]?.focus();
  };

  // Tabbing out of the trigger + panel closes it. A null relatedTarget (Safari/macOS Firefox don't focus buttons on
  // click) must not close it before the click lands; outside clicks are handled by the document pointerdown.
  const handleBlur = (e: React.FocusEvent<HTMLLIElement>) => {
    const next = e.relatedTarget as Node | null;
    if (open && next && !e.currentTarget.contains(next)) dropdown.close();
  };

  const select = (id: UsecaseId) => {
    triggerRef.current?.focus(); // keep keyboard focus on the bar instead of a now-hidden item
    dropdown.close();
    onSelect(id);
  };

  return (
    <li
      className="relative shrink-0"
      onPointerEnter={(e) => e.pointerType !== 'touch' && dropdown.hoverEnter(group.id)}
      onPointerLeave={(e) => e.pointerType !== 'touch' && dropdown.hoverLeave()}
      onBlur={handleBlur}
    >
      <button
        ref={triggerRef}
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        disabled={busy}
        onClick={handleTriggerClick}
        onKeyDown={handleTriggerKeyDown}
        className={`${navTopItemClass(active, open)} flex items-center gap-1`}
      >
        {group.label}
        <ChevronDown
          aria-hidden="true"
          className={`h-4 w-4 motion-safe:transition-transform motion-safe:duration-200 ${open ? 'rotate-180' : ''}`}
        />
        {active && <span aria-hidden="true" className="absolute inset-x-3 -bottom-0.5 h-[3px] rounded-full bg-blush-500 xl:inset-x-4" />}
      </button>

      <div
        id={panelId}
        // visibility transitions only on close: when opening it must flip at once, or focus() lands on a hidden item.
        // Closing panels get pointer-events-none: while fading out they are still visible and would catch hover.
        className={`absolute top-full w-80 pt-4 duration-150 ease-out ${alignEnd ? 'right-0' : 'left-1/2 -translate-x-1/2'} ${
          open
            ? 'visible translate-y-0 opacity-100 motion-safe:transition-[opacity,translate]'
            : 'pointer-events-none invisible -translate-y-1 opacity-0 motion-safe:transition-[opacity,translate,visibility]'
        }`}
      >
        <ul
          ref={listRef}
          onKeyDown={handleListKeyDown}
          className="space-y-1 rounded-2xl border border-line bg-surface p-2 shadow-[0_12px_32px_rgba(69,48,63,0.12)]"
        >
          {group.items.map(({ id, label, icon: Icon, badge }) => {
            const current = id === currentUsecase;
            return (
              <li key={id}>
                <button
                  type="button"
                  onClick={() => select(id)}
                  disabled={busy}
                  aria-current={current ? 'page' : undefined}
                  className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${ITEM_FOCUS_RING} ${
                    current ? 'bg-blush-50' : 'hover:bg-cream-100'
                  }`}
                >
                  <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${tone.bubble}`}>
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className={`block text-sm font-bold ${current ? 'text-blush-600' : 'text-ink group-hover:text-blush-700'}`}>
                      {label}
                    </span>
                    {badge && <span className="block text-xs text-ink-soft">{badge}</span>}
                  </span>
                  {current && <Check className="h-4 w-4 shrink-0 text-blush-600" aria-hidden="true" />}
                </button>
              </li>
            );
          })}
        </ul>
      </div>
      {/* Nub arrow lives in the <li> so it stays centred under the trigger whatever the panel alignment. */}
      <span
        aria-hidden="true"
        className={`absolute left-1/2 top-[calc(100%+11px)] h-3 w-3 -translate-x-1/2 rotate-45 rounded-tl-[3px] border-l border-t border-line bg-surface duration-150 ${
          open ? 'visible opacity-100 motion-safe:transition-opacity' : 'pointer-events-none invisible opacity-0 motion-safe:transition-[opacity,visibility]'
        }`}
      />
    </li>
  );
};
