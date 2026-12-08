import React, { useCallback, useEffect, useState } from 'react';
import { api } from '@legacy/services/api-client';
import type { SrsStats } from '@legacy/types';
import { AccountSummaryCard } from '@legacy/components/AccountSummaryCard';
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

const vocabularyBackground = new URL('../../assets/vocab-review-background.jpg', import.meta.url).href;

export const VocabStudio: React.FC<{ onNavigateToProgress: () => void }> = ({ onNavigateToProgress }) => {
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
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-5">
      <header className="space-y-4">
        <div
          className="grid gap-4 rounded-2xl border border-line bg-cover bg-center p-3 sm:grid-cols-[minmax(0,1fr)_220px] sm:items-start sm:p-4"
          style={{
            backgroundImage: `linear-gradient(90deg, rgba(255,255,255,.78), rgba(255,255,255,.62)), url("${vocabularyBackground}")`,
          }}
        >
          <div className="min-w-0">
            <h1 className="font-display text-2xl font-bold text-ink">Từ vựng</h1>
            <p className="mt-1 text-sm text-ink-soft">Ôn thẻ từ của bạn, làm bài tập và thêm từ mới.</p>
          </div>
          <AccountSummaryCard
            description="Theo dõi kết quả và hoạt động học tập của bạn."
            actionLabel="Thống kê kết quả"
            onActionClick={onNavigateToProgress}
          />
        </div>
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
              className={`rounded-full px-4 py-1.5 text-sm font-semibold transition-colors disabled:opacity-50 ${
                tab === id ? 'bg-blush-600 text-white' : 'border border-line bg-surface text-ink hover:bg-blush-50'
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
