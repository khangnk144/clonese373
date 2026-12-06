// Shared look of the desktop top-level entries (plain links and dropdown triggers) so both stay identical.
export const NAV_FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2';

/** `active` = current page is (inside) this entry; `open` = its dropdown is showing.
 *  The current page is marked once (accent text + underline drawn by the caller), never with a filled pill too. */
export const navTopItemClass = (active: boolean, open = false): string =>
  `relative whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${NAV_FOCUS_RING} ${
    active ? 'text-blush-700' : open ? 'text-ink' : 'text-ink-soft hover:text-ink'
  }`;
