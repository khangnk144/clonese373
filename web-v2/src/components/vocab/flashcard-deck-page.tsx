import React, { useCallback, useEffect, useState } from 'react';
import { Shuffle } from 'lucide-react';
import { PippiMascot } from '@legacy/components/PippiMascot';
import { api, ApiError } from '@legacy/services/api-client';
import type { SrsCard } from '@legacy/types';
import { FlashcardPractice } from './flashcard-practice';
import { WordCard } from './word-card';

interface FlashcardDeckPageProps {
  onChanged: () => void;
  onGoToExercise: () => void;
  onGoToAdd: () => void;
}

const errorText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : e instanceof Error ? e.message : 'Có lỗi xảy ra, thử lại sau.';

export const FlashcardDeckPage: React.FC<FlashcardDeckPageProps> = ({ onChanged, onGoToExercise, onGoToAdd }) => {
  const [cards, setCards] = useState<SrsCard[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // null = list view; otherwise a practice session (shuffled or in list order).
  const [practice, setPractice] = useState<{ shuffled: boolean } | null>(null);

  const load = useCallback(() => {
    api.srsCards().then((c) => { setCards(c); setError(null); }).catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);

  const remove = async (c: SrsCard) => {
    if (!window.confirm(`Xoá thẻ «${c.word}»?`)) return;
    try {
      await api.srsDeleteCard(c.card_id);
      load();
      onChanged();
    } catch (e) {
      setError(errorText(e));
    }
  };

  if (!cards) {
    return error
      ? <p role="alert" className="text-sm text-red-700">{error}</p>
      : <p className="text-sm text-ink-soft">Đang tải…</p>;
  }

  if (practice && cards.length > 0) {
    return (
      <FlashcardPractice
        cards={cards}
        shuffled={practice.shuffled}
        onExit={() => setPractice(null)}
        onGoToExercise={onGoToExercise}
      />
    );
  }

  return (
    <section className="space-y-4">
      <h2 className="font-display text-xl font-bold text-ink">Từ vựng của tôi</h2>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {cards.length === 0 ? (
        <div className="flex items-center gap-4 rounded-2xl border border-line bg-surface p-6">
          <PippiMascot size={64} />
          <p className="text-sm text-ink-soft">
            Chưa có thẻ nào.{' '}
            <button type="button" onClick={onGoToAdd} className="font-semibold text-blush-600 underline hover:text-blush-700">
              Thêm từ mới
            </button>
          </p>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setPractice({ shuffled: false })}
              className="rounded-xl bg-blush-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blush-700"
            >
              Luyện tập flashcards
            </button>
            <button
              type="button"
              onClick={() => setPractice({ shuffled: true })}
              className="inline-flex items-center gap-2 rounded-xl border border-line bg-surface px-4 py-2.5 text-sm font-semibold text-ink hover:bg-blush-50"
            >
              <Shuffle className="h-4 w-4" aria-hidden="true" />
              Xem ngẫu nhiên
            </button>
            <span className="text-sm text-ink-soft tabular-nums sm:ml-auto">{cards.length} từ</span>
          </div>
          <div className="space-y-3">
            {cards.map((c) => (
              <WordCard key={c.card_id} card={c} onDelete={(card) => void remove(card)} />
            ))}
          </div>
        </>
      )}
    </section>
  );
};
