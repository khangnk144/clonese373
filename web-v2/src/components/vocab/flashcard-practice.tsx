import React, { useCallback, useEffect, useRef, useState } from 'react';
import { BookmarkPlus, Check, ChevronsRight, Frown, Meh, Smile, X } from 'lucide-react';
import { api } from '@legacy/services/api-client';
import type { SrsCard } from '@legacy/types';
import { PippiMascot } from '@legacy/components/PippiMascot';
import { FlipCard } from './flip-card';
import { isFinished, rateCurrent, startPractice, type PracticeState, type Rating } from './practice-queue';

interface FlashcardPracticeProps {
  cards: SrsCard[];
  shuffled: boolean;
  onExit: () => void;
  onGoToExercise: () => void;
  onReviewed?: () => void;
  isSavedWord?: (word: string) => boolean;
  onSaveWord?: (card: SrsCard) => Promise<void>;
}

const RATINGS: { rating: Rating; label: string; key: string; icon: React.ElementType; color: string }[] = [
  { rating: 'easy', label: 'Dễ', key: '1', icon: Smile, color: 'text-emerald-700' },
  { rating: 'medium', label: 'Trung bình', key: '2', icon: Meh, color: 'text-amber-700' },
  { rating: 'hard', label: 'Khó', key: '3', icon: Frown, color: 'text-red-700' },
  { rating: 'known', label: 'Đã biết, bỏ qua', key: '4', icon: ChevronsRight, color: 'text-ink-soft' },
];

const isTextField = (t: EventTarget | null): boolean =>
  t instanceof HTMLElement && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName));
const isClickable = (t: EventTarget | null): boolean =>
  t instanceof HTMLElement && ['BUTTON', 'A'].includes(t.tagName);

export const FlashcardPractice: React.FC<FlashcardPracticeProps> = ({
  cards,
  shuffled,
  onExit,
  onGoToExercise,
  onReviewed,
  isSavedWord,
  onSaveWord,
}) => {
  const [state, setState] = useState<PracticeState>(() => startPractice(cards, shuffled));
  const [flipped, setFlipped] = useState(false);
  const [savingWord, setSavingWord] = useState(false);
  const [savingReview, setSavingReview] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const finished = isFinished(state);
  const rootRef = useRef<HTMLDivElement>(null);

  // Like study4, the card and the rating bar should fit on screen together: skip past the page header and stats.
  // scroll-mt on the root leaves room for the sticky header (2 rows below lg, 1 row from lg).
  useEffect(() => {
    const smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    rootRef.current?.scrollIntoView({ block: 'start', behavior: smooth ? 'smooth' : 'auto' });
  }, []);

  const rate = useCallback(
    async (rating: Rating) => {
      if (savingReview) return;
      // Drop focus from the button that was just pressed so Space/Enter do not re-trigger it on the next card.
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
      const ratedCard = state.queue[0];
      if (!ratedCard) return;
      setActionError(null);
      if (!ratedCard.card_id.startsWith('preset-')) {
        setSavingReview(true);
        try {
          await api.srsFlashcardReview(ratedCard.card_id, rating);
          onReviewed?.();
        } catch (err) {
          setActionError(
            err instanceof Error && err.message
              ? err.message
              : 'Không lưu được lượt ôn tập. Vui lòng thử lại.',
          );
          return;
        } finally {
          setSavingReview(false);
        }
      }
      setState((s) => rateCurrent(s, rating));
      setFlipped(false);
    },
    [savingReview, state.queue, onReviewed],
  );

  const restart = () => {
    setActionError(null);
    setState(startPractice(cards, shuffled));
    setFlipped(false);
  };

  // Latest handlers in a ref so the window listener is registered once.
  const handlers = useRef({ rate, flip: () => setFlipped((f) => !f), finished, savingReview });
  handlers.current = { rate, flip: () => setFlipped((f) => !f), finished, savingReview };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.repeat) return;
      if (isTextField(e.target) || handlers.current.finished || handlers.current.savingReview) return;
      const item = RATINGS.find((r) => r.key === e.key);
      if (item) {
        e.preventDefault();
        void handlers.current.rate(item.rating);
      } else if ((e.key === ' ' || e.key === 'Enter') && !isClickable(e.target)) {
        e.preventDefault();
        handlers.current.flip();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  if (finished) {
    return (
      <div className="space-y-5 rounded-2xl border border-line bg-surface p-8 text-center shadow-sm">
        <PippiMascot size={64} mood="celebrating" className="mx-auto" />
        <p className="font-display text-xl font-bold text-ink">Xong lượt luyện</p>
        <ul className="mx-auto grid max-w-md grid-cols-2 gap-2 text-sm text-ink sm:grid-cols-4">
          {RATINGS.map(({ rating, label, icon: Icon, color }) => (
            <li key={rating} className="rounded-xl border border-line px-3 py-2">
              <Icon className={`mx-auto h-5 w-5 ${color}`} aria-hidden="true" />
              <span className="block text-xs text-ink-soft">{label}</span>
              <span className="font-semibold tabular-nums">{state.counts[rating]}</span>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap justify-center gap-3">
          <button type="button" onClick={restart} className="rounded-xl border border-line bg-surface px-5 py-2 text-sm font-semibold text-ink hover:bg-blush-50">
            Luyện lại
          </button>
          <button type="button" onClick={onGoToExercise} className="rounded-xl bg-blush-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blush-700">
            Làm bài tập
          </button>
          <button type="button" onClick={onExit} className="rounded-xl px-4 py-2 text-sm font-semibold text-ink-soft hover:bg-blush-50">
            Về danh sách
          </button>
        </div>
      </div>
    );
  }

  const current = state.queue[0];
  const pressCount = Object.values(state.counts).reduce((sum, n) => sum + n, 0);
  const position = Math.min(state.done + 1, state.total);
  return (
    <div ref={rootRef} className="scroll-mt-32 space-y-4 lg:scroll-mt-24">
      <p role="note" className="rounded-xl border border-line bg-blush-50 px-4 py-3 text-sm text-ink-soft">
        Lượt ôn tập thẻ trong thư viện cá nhân sẽ được ghi nhận vào tài khoản. Muốn agent chấm đặt câu và xếp lịch SM-2, hãy làm phần Bài tập.
      </p>
      <div className="flex items-center gap-3">
        <span className="text-sm font-semibold tabular-nums text-ink" aria-live="polite">Thẻ {position}/{state.total}</span>
        <div
          role="progressbar"
          aria-label="Tiến độ lượt luyện"
          aria-valuemin={0}
          aria-valuemax={state.total}
          aria-valuenow={state.done}
          className="h-2 flex-1 overflow-hidden rounded-full bg-blush-100"
        >
          <div className="h-full rounded-full bg-blush-500 transition-[width]" style={{ width: `${(state.done / state.total) * 100}%` }} />
        </div>
        <button type="button" onClick={onExit} className="inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-sm font-semibold text-ink-soft hover:bg-blush-50">
          <X className="h-4 w-4" aria-hidden="true" />
          Thoát
        </button>
      </div>
      {/* New key per rating: the next card mounts fresh and unflipped, so it never animates back from the
          flipped side (which would flash the next card's definition). */}
      <FlipCard key={pressCount} card={current} flipped={flipped} onFlip={() => setFlipped((f) => !f)} />
      {current.card_id.startsWith('preset-') && onSaveWord && (
        <div className="flex justify-end">
          {isSavedWord?.(current.word) ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
              <Check className="h-3.5 w-3.5" aria-hidden="true" />
              Đã lưu vào thư viện
            </span>
          ) : (
            <button
              type="button"
              disabled={savingWord}
              onClick={() => {
                setSavingWord(true);
                setActionError(null);
                void onSaveWord(current)
                  .catch((err) => {
                    setActionError(
                      err instanceof Error && err.message
                        ? err.message
                        : 'Không lưu được từ vào thư viện.',
                    );
                  })
                  .finally(() => setSavingWord(false));
              }}
              className="inline-flex items-center gap-1.5 rounded-full border border-blush-200 bg-blush-50 px-3.5 py-1 text-xs font-semibold text-blush-700 hover:bg-blush-100 disabled:opacity-60"
            >
              <BookmarkPlus className="h-3.5 w-3.5" aria-hidden="true" />
              {savingWord ? 'Đang lưu…' : 'Thêm vào thư viện của tôi'}
            </button>
          )}
        </div>
      )}
      {actionError && (
        <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2 text-sm text-red-800">
          {actionError}
        </p>
      )}
      <div className="grid grid-cols-4 gap-2 rounded-2xl border border-line bg-surface p-2">
        {RATINGS.map(({ rating, label, key, icon: Icon, color }) => (
          <button
            key={rating}
            type="button"
            disabled={savingReview}
            onClick={() => void rate(rating)}
            aria-keyshortcuts={key}
            className={`flex flex-col items-center gap-1 rounded-xl px-1 py-3 text-center text-xs font-semibold hover:bg-blush-50 disabled:cursor-not-allowed disabled:opacity-60 sm:text-sm ${color}`}
          >
            <Icon className="h-6 w-6" aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>
    </div>
  );
};
