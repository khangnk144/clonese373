import React, { useCallback, useEffect, useState } from 'react';
import { api } from '@legacy/services/api-client';
import type { SrsStats } from '@legacy/types';
import { FlashcardDeckPage } from './flashcard-deck-page';
import { VocabExercise } from './vocab-exercise';
import { VocabAddWord } from './vocab-add-word';
import { VocabStatsRow } from './vocab-stats-row';
import { vocabMessage } from './vocab-shared';

type Tab = 'flashcards' | 'exercise' | 'add';
const TABS: [Tab, string][] = [
  ['flashcards', 'Flashcards'],
  ['exercise', 'Bài tập'],
  ['add', 'Thêm từ'],
];

export const VocabStudio: React.FC = () => {
  const [tab, setTab] = useState<Tab>('flashcards');
  // Tạo thẻ hàng loạt đang chạy: đổi tab sẽ huỷ giao diện và mất trạng thái từng từ.
  const [locked, setLocked] = useState(false);
  const [stats, setStats] = useState<SrsStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refreshStats = useCallback(() => {
    api.srsStats().then((s) => { setStats(s); setError(null); }).catch((e) => setError(vocabMessage(e)));
  }, []);
  useEffect(refreshStats, [refreshStats]);

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-5">
      <header className="space-y-4">
        <h1 className="font-display text-2xl font-bold text-ink">Từ vựng</h1>
        <VocabStatsRow stats={stats} />
        {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
        <div className="flex flex-wrap gap-2" role="group" aria-label="Phần từ vựng">
          {TABS.map(([id, label]) => (
            <button
              key={id}
              type="button"
              disabled={locked && id !== tab}
              aria-current={tab === id ? 'page' : undefined}
              onClick={() => setTab(id)}
              className={`rounded-full px-5 py-2 text-sm font-semibold transition disabled:opacity-50 ${
                tab === id ? 'bg-blush-600 text-white' : 'bg-cream-100 text-ink hover:bg-cream-200'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      {tab === 'flashcards' && (
        <FlashcardDeckPage onChanged={refreshStats} onGoToExercise={() => setTab('exercise')} onGoToAdd={() => setTab('add')} />
      )}
      {tab === 'exercise' && (
        <VocabExercise onChanged={refreshStats} onGoToFlashcards={() => setTab('flashcards')} onGoToAdd={() => setTab('add')} />
      )}
      {tab === 'add' && <VocabAddWord onChanged={refreshStats} onLock={setLocked} />}
    </div>
  );
};
