import type { Tone } from './nav-items';

// Complete static class strings: Tailwind only generates classes it can see verbatim in source.
// Text colours are the AA-checked ones from design.md §2; the lighter shades are decorative only.
export interface ToneStyle {
  /** Icon bubble (background + icon colour). */
  bubble: string;
  /** Badge chip. */
  chip: string;
  /** Decorative ✦ marker before section titles. */
  marker: string;
  /** Inactive sub-tab pill. */
  pill: string;
}

export const TONE_STYLES: Readonly<Record<Tone, ToneStyle>> = {
  peach: {
    bubble: 'bg-peach-100 text-peach-700',
    chip: 'bg-peach-100 text-peach-700',
    marker: 'text-peach-700',
    pill: 'bg-peach-50 text-ink hover:bg-peach-100',
  },
  blush: {
    bubble: 'bg-blush-100 text-blush-600',
    chip: 'bg-blush-100 text-blush-700',
    marker: 'text-blush-500',
    pill: 'bg-blush-50 text-ink hover:bg-blush-100',
  },
  lavender: {
    bubble: 'bg-lavender-100 text-lavender-600',
    chip: 'bg-lavender-100 text-lavender-600',
    marker: 'text-lavender-300',
    pill: 'bg-lavender-50 text-ink hover:bg-lavender-100',
  },
};
