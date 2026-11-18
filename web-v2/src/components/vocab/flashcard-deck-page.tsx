import React, { useCallback, useEffect, useState } from 'react';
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
      <h2 className="font-display text-2xl font-bold text-ink">Flashcards: Từ vựng của tôi</h2>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {cards.length === 0 ? (
        <p className="rounded-3xl border border-line bg-surface p-6 text-sm text-ink-soft">
          Chưa có thẻ nào.{' '}
          <button type="button" onClick={onGoToAdd} className="font-semibold text-blush-600 underline hover:text-blush-700">
            Thêm từ mới
          </button>
        </p>
      ) : (
        <>
          <button
            type="button"
            onClick={() => setPractice({ shuffled: false })}
            className="w-full rounded-2xl border border-blush-200 bg-blush-50 px-4 py-3 text-base font-semibold text-blush-600 hover:bg-blush-100 hover:text-blush-700"
          >
            Luyện tập flashcards
          </button>
          <button
            type="button"
            onClick={() => setPractice({ shuffled: true })}
            className="block text-sm font-semibold text-blush-600 hover:text-blush-700 hover:underline"
          >
            🔀 Xem ngẫu nhiên
          </button>
          <p className="text-sm text-ink-soft">Danh sách có {cards.length} từ</p>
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
