import { ApiError } from '@legacy/services/api-client';
import type { SrsCard } from '@legacy/types';

/** Same rule as the server's "Thẻ mới" stat: SM-2 also resets repetitions to 0 after a lapse, so check history too. */
export const isNewCard = (card: SrsCard): boolean => card.repetitions === 0 && card.last_reviewed === null;

/** Backend limit for an exercise answer (api/srs_routes.py ReviewIn.answer). */
export const ANSWER_MAX_LENGTH = 500;

export const vocabCard = 'bg-white border border-line rounded-3xl shadow-[0_2px_12px_rgba(74,58,64,0.06)]';
export const vocabPrimaryBtn =
  'inline-flex items-center justify-center rounded-full bg-blush-600 px-6 py-2.5 text-sm font-semibold text-white shadow-[0_4px_14px_rgba(199,60,120,0.25)] hover:bg-blush-700 disabled:opacity-60 disabled:shadow-none transition';
export const vocabInput =
  'w-full rounded-xl border border-line bg-white px-3 py-2 text-sm text-ink placeholder:text-ink-soft focus:outline-none focus:border-blush-600 focus:ring-2 focus:ring-blush-200';

export const vocabMessage = (e: unknown): string =>
  e instanceof ApiError || e instanceof Error ? e.message : 'Có lỗi xảy ra.';
