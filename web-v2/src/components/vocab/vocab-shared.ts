import { ApiError } from '@legacy/services/api-client';
import type { SrsCard } from '@legacy/types';

/** Same rule as the server's "Thẻ mới" stat: SM-2 also resets repetitions to 0 after a lapse, so check history too. */
export const isNewCard = (card: SrsCard): boolean => card.repetitions === 0 && card.last_reviewed === null;

/** Backend limit for an exercise answer (api/srs_routes.py ReviewIn.answer). */
export const ANSWER_MAX_LENGTH = 500;

export const vocabCard = 'bg-surface border border-line rounded-2xl shadow-sm';
export const vocabPrimaryBtn =
  'inline-flex items-center justify-center rounded-xl bg-blush-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blush-700 disabled:opacity-60 transition-colors';
export const vocabInput =
  'w-full rounded-xl border border-line bg-white px-3 py-2 text-sm text-ink placeholder:text-ink-soft focus:outline-none focus:border-blush-600 focus:ring-2 focus:ring-blush-200';

export const vocabMessage = (e: unknown): string =>
  e instanceof ApiError || e instanceof Error ? e.message : 'Có lỗi xảy ra.';

/** ISO date (yyyy-MM-dd) to dd/MM/yyyy for display. */
export const formatDueDate = (iso: string): string => iso.split('-').reverse().join('/');
