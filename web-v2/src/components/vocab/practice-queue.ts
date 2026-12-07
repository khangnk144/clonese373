// Pure helpers for the local flashcard round. Nothing here touches the API: the SM-2 schedule
// only changes through the agent-graded exercise.
import type { SrsCard } from '@legacy/types';

export type Rating = 'easy' | 'medium' | 'hard' | 'known';

export interface PracticeState {
  queue: SrsCard[];
  /** Cards that have left this round (rated easy / known). */
  done: number;
  total: number;
  counts: Record<Rating, number>;
}

// How many cards later a re-queued card comes back.
const REQUEUE_GAP: Partial<Record<Rating, number>> = { medium: 4, hard: 2 };

export const emptyCounts = (): Record<Rating, number> => ({ easy: 0, medium: 0, hard: 0, known: 0 });

export const shuffle = <T,>(items: readonly T[]): T[] => {
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
};

export const startPractice = (cards: readonly SrsCard[], shuffled: boolean): PracticeState => ({
  queue: shuffled ? shuffle(cards) : [...cards],
  done: 0,
  total: cards.length,
  counts: emptyCounts(),
});

export const isFinished = (s: PracticeState): boolean => s.queue.length === 0;

/** Applies a rating to the card at the head of the queue. */
export const rateCurrent = (s: PracticeState, rating: Rating): PracticeState => {
  if (!s.queue.length) return s;
  const [head, ...rest] = s.queue;
  const counts = { ...s.counts, [rating]: s.counts[rating] + 1 };
  const gap = REQUEUE_GAP[rating];
  if (gap === undefined) return { ...s, queue: rest, done: s.done + 1, counts };
  const at = Math.min(gap, rest.length);
  return { ...s, queue: [...rest.slice(0, at), head, ...rest.slice(at)], counts };
};
