import { useCallback, useEffect, useRef, useState } from 'react';
import type { RefObject } from 'react';

/** How the open dropdown got opened: hover-opened ones close when the pointer leaves, the others stay until dismissed. */
type OpenedBy = 'hover' | 'click' | 'keyboard';

// Small delays stop the panel flickering when the pointer just crosses the bar.
const HOVER_OPEN_DELAY_MS = 90;
const HOVER_CLOSE_DELAY_MS = 180;

export const navPanelId = (groupId: string): string => `nav-panel-${groupId}`;

export interface NavDropdownState {
  openId: string | null;
  open: (id: string, by: OpenedBy) => void;
  close: () => void;
  /** Mouse/touch click on a trigger: opens, pins a hover-opened panel, or closes a pinned one. */
  toggleByClick: (id: string) => void;
  hoverEnter: (id: string) => void;
  hoverLeave: () => void;
}

/**
 * One dropdown open at a time across the desktop bar. Closes on outside pointerdown, Esc (focus goes back to the
 * trigger when it was inside the bar), whenever `closeKey` changes (route change) and while `disabled` (busy).
 */
export function useNavDropdownState(
  rootRef: RefObject<HTMLElement | null>,
  closeKey: string,
  disabled: boolean
): NavDropdownState {
  const [openId, setOpenId] = useState<string | null>(null);
  const openIdRef = useRef<string | null>(null);
  const openedByRef = useRef<OpenedBy | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clearTimer = () => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = null;
  };

  const set = useCallback((id: string | null, by: OpenedBy | null) => {
    clearTimer();
    openIdRef.current = id;
    openedByRef.current = by;
    setOpenId(id);
  }, []);

  const open = useCallback((id: string, by: OpenedBy) => set(id, by), [set]);
  const close = useCallback(() => set(null, null), [set]);

  const toggleByClick = useCallback(
    (id: string) => {
      if (openIdRef.current !== id) set(id, 'click');
      else if (openedByRef.current === 'hover') set(id, 'click');
      else set(null, null);
    },
    [set]
  );

  const hoverEnter = useCallback(
    (id: string) => {
      if (disabled) return;
      // A keyboard user is inside an open panel: a stray pointer must not yank the panel (and focus) away.
      if (openedByRef.current === 'keyboard' && rootRef.current?.contains(document.activeElement)) return;
      clearTimer();
      if (openIdRef.current === id) return;
      // Moving across the bar while a panel is already open switches instantly, like a menubar.
      if (openIdRef.current !== null) set(id, 'hover');
      else timerRef.current = setTimeout(() => set(id, 'hover'), HOVER_OPEN_DELAY_MS);
    },
    [disabled, rootRef, set]
  );

  const hoverLeave = useCallback(() => {
    clearTimer();
    if (openIdRef.current !== null && openedByRef.current === 'hover') {
      timerRef.current = setTimeout(() => set(null, null), HOVER_CLOSE_DELAY_MS);
    }
  }, [set]);

  useEffect(() => {
    close();
  }, [closeKey, close]);

  useEffect(() => {
    if (disabled) close();
  }, [disabled, close]);

  useEffect(() => clearTimer, []);

  useEffect(() => {
    if (openId === null) return;
    const onPointerDown = (e: PointerEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) close();
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      const root = rootRef.current;
      const focusInside = !!root && root.contains(document.activeElement);
      close();
      if (focusInside) root?.querySelector<HTMLElement>(`[aria-controls="${navPanelId(openId)}"]`)?.focus();
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [openId, rootRef, close]);

  return { openId, open, close, toggleByClick, hoverEnter, hoverLeave };
}
