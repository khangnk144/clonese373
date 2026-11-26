// Shared look of the desktop top-level entries (plain links and dropdown triggers) so both stay identical.
export const NAV_FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2';

/** `active` = current page is (inside) this entry; `open` = its dropdown is showing. */
export const navTopItemClass = (active: boolean, open = false): string =>
  `relative whitespace-nowrap rounded-full px-3 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 xl:px-4 ${NAV_FOCUS_RING} ${
    active
      ? 'bg-blush-50 text-blush-600'
      : open
        ? 'bg-cream-100 text-ink'
        : 'text-ink-soft hover:bg-cream-100 hover:text-ink'
  }`;
