import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { BookMarked, BookmarkPlus, Check, FileText, Layers, Shuffle, Sparkles } from 'lucide-react';
import { PippiMascot } from '@legacy/components/PippiMascot';
import { api, ApiError } from '@legacy/services/api-client';
import type { SrsCard } from '@legacy/types';
import { FlashcardPractice } from './flashcard-practice';
import { EXAM_PACKS, TOPIC_PACKS, toPreviewSrsCard, type FlashcardPack, type PresetWord } from './preset-flashcards';
import { WordCard } from './word-card';

interface FlashcardDeckPageProps {
  onChanged: () => void;
  onGoToExercise: () => void;
  onGoToAdd: () => void;
}

type DeckSource = 'my' | 'topic' | 'exam';

const errorText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : e instanceof Error ? e.message : 'Có lỗi xảy ra, thử lại sau.';

export const FlashcardDeckPage: React.FC<FlashcardDeckPageProps> = ({ onChanged, onGoToExercise, onGoToAdd }) => {
  const [cards, setCards] = useState<SrsCard[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [source, setSource] = useState<DeckSource>('my');
  const [selectedPackId, setSelectedPackId] = useState<string>(TOPIC_PACKS[0].id);
  const [addingWord, setAddingWord] = useState<string | null>(null);
  const [addingPack, setAddingPack] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  // null = list view; otherwise a practice session (cards + shuffled flag).
  const [practice, setPractice] = useState<{ cards: SrsCard[]; shuffled: boolean } | null>(null);

  const load = useCallback(() => {
    api.srsCards().then((c) => { setCards(c); setError(null); }).catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);

  const savedWordSet = useMemo(
    () => new Set((cards ?? []).map((c) => c.word.trim().toLowerCase())),
    [cards],
  );
  const isSavedWord = useCallback(
    (word: string) => savedWordSet.has(word.trim().toLowerCase()),
    [savedWordSet],
  );

  const switchSource = (next: DeckSource) => {
    setSource(next);
    setNotice(null);
    setError(null);
    if (next === 'topic') setSelectedPackId(TOPIC_PACKS[0].id);
    if (next === 'exam') setSelectedPackId(EXAM_PACKS[0].id);
  };

  const activePacks: FlashcardPack[] = source === 'topic' ? TOPIC_PACKS : EXAM_PACKS;
  const activePack = activePacks.find((p) => p.id === selectedPackId) ?? activePacks[0];

  const addPresetWord = async (item: PresetWord, throwOnError = false) => {
    setAddingWord(item.word);
    setError(null);
    setNotice(null);
    try {
      await api.srsAddCard({
        word: item.word,
        meaning: item.meaning,
        example: item.example,
        collocations: item.collocations,
        forms: item.forms,
        source: 'topic',
      });
      load();
      onChanged();
      setNotice(`Đã thêm «${item.word}» vào thư viện từ vựng của bạn.`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        load();
        setNotice(`Từ «${item.word}» đã có trong thư viện của bạn.`);
      } else {
        const msg = errorText(e);
        setError(msg);
        if (throwOnError) throw new Error(msg);
      }
    } finally {
      setAddingWord(null);
    }
  };

  const addWholePack = async (pack: FlashcardPack) => {
    const missing = pack.words.filter((w) => !isSavedWord(w.word));
    if (missing.length === 0) return;
    setAddingPack(true);
    setError(null);
    setNotice(null);
    let added = 0;
    for (const item of missing) {
      try {
        await api.srsAddCard({
          word: item.word,
          meaning: item.meaning,
          example: item.example,
          collocations: item.collocations,
          forms: item.forms,
          source: 'topic',
        });
        added += 1;
      } catch (e) {
        if (!(e instanceof ApiError && e.status === 409)) {
          setError(errorText(e));
          break;
        }
      }
    }
    load();
    onChanged();
    if (added > 0) {
      setNotice(`Đã thêm ${added} từ mới từ bộ «${pack.title}» vào thư viện của bạn.`);
    }
    setAddingPack(false);
  };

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

  if (practice && practice.cards.length > 0) {
    return (
      <FlashcardPractice
        cards={practice.cards}
        shuffled={practice.shuffled}
        onExit={() => {
          setPractice(null);
          load();
          onChanged();
        }}
        onGoToExercise={onGoToExercise}
        onReviewed={() => {
          load();
          onChanged();
        }}
        isSavedWord={isSavedWord}
        onSaveWord={async (card) => {
          await addPresetWord(
            {
              word: card.word,
              meaning: card.meaning,
              example: card.example,
              collocations: card.collocations,
              forms: [],
            },
            true,
          );
        }}
      />
    );
  }

  const packPreviewCards = activePack.words.map((w) => toPreviewSrsCard(activePack.id, w));
  const missingInPack = activePack.words.filter((w) => !isSavedWord(w.word)).length;

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-xl font-bold text-ink">Flashcards từ vựng</h2>
        <div className="inline-flex rounded-xl border border-line bg-surface p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => switchSource('my')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition-colors ${
              source === 'my' ? 'bg-blush-600 text-white' : 'text-ink-soft hover:text-ink'
            }`}
          >
            <BookMarked className="h-3.5 w-3.5" aria-hidden="true" />
            Thư viện của tôi ({cards.length})
          </button>
          <button
            type="button"
            onClick={() => switchSource('topic')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition-colors ${
              source === 'topic' ? 'bg-blush-600 text-white' : 'text-ink-soft hover:text-ink'
            }`}
          >
            <Layers className="h-3.5 w-3.5" aria-hidden="true" />
            Theo chủ đề
          </button>
          <button
            type="button"
            onClick={() => switchSource('exam')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition-colors ${
              source === 'exam' ? 'bg-blush-600 text-white' : 'text-ink-soft hover:text-ink'
            }`}
          >
            <FileText className="h-3.5 w-3.5" aria-hidden="true" />
            Theo đề thi
          </button>
        </div>
      </div>

      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {notice && (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm text-emerald-800">
          {notice}
        </p>
      )}

      {source === 'my' ? (
        cards.length === 0 ? (
          <div className="flex flex-wrap items-center gap-4 rounded-2xl border border-line bg-surface p-6">
            <PippiMascot size={64} />
            <div className="space-y-1.5 text-sm text-ink-soft">
              <p>Chưa có thẻ nào trong thư viện của bạn.</p>
              <div className="flex flex-wrap gap-3">
                <button type="button" onClick={onGoToAdd} className="font-semibold text-blush-600 underline hover:text-blush-700">
                  Thêm từ mới
                </button>
                <button type="button" onClick={() => switchSource('topic')} className="font-semibold text-blush-600 underline hover:text-blush-700">
                  Khám phá bộ từ theo chủ đề
                </button>
                <button type="button" onClick={() => switchSource('exam')} className="font-semibold text-blush-600 underline hover:text-blush-700">
                  Xem từ vựng theo đề thi
                </button>
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setPractice({ cards, shuffled: false })}
                className="rounded-xl bg-blush-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blush-700"
              >
                Luyện tập flashcards
              </button>
              <button
                type="button"
                onClick={() => setPractice({ cards, shuffled: true })}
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
        )
      ) : (
        <div className="space-y-4">
          {/* Pack selector pills */}
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {activePacks.map((pack) => {
              const active = pack.id === activePack.id;
              return (
                <button
                  key={pack.id}
                  type="button"
                  onClick={() => setSelectedPackId(pack.id)}
                  className={`rounded-2xl border p-3.5 text-left transition-colors ${
                    active
                      ? 'border-blush-600 bg-blush-50/70 ring-1 ring-blush-600'
                      : 'border-line bg-surface hover:bg-blush-50/40'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-display text-sm font-bold text-ink">{pack.title}</span>
                    <span className="rounded-full bg-page px-2 py-0.5 text-xs font-semibold text-ink-soft">
                      {pack.words.length} từ
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-ink-soft">{pack.subtitle}</p>
                </button>
              );
            })}
          </div>

          {/* Pack actions */}
          <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-line bg-surface p-4">
            <button
              type="button"
              onClick={() => setPractice({ cards: packPreviewCards, shuffled: false })}
              className="rounded-xl bg-blush-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blush-700"
            >
              Luyện bộ này
            </button>
            <button
              type="button"
              onClick={() => setPractice({ cards: packPreviewCards, shuffled: true })}
              className="inline-flex items-center gap-2 rounded-xl border border-line bg-page px-4 py-2.5 text-sm font-semibold text-ink hover:bg-blush-50"
            >
              <Shuffle className="h-4 w-4" aria-hidden="true" />
              Xem ngẫu nhiên
            </button>
            <button
              type="button"
              disabled={addingPack || missingInPack === 0}
              onClick={() => void addWholePack(activePack)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-blush-200 bg-blush-50 px-4 py-2.5 text-sm font-semibold text-blush-700 hover:bg-blush-100 disabled:cursor-not-allowed disabled:opacity-60 sm:ml-auto"
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              {missingInPack === 0
                ? 'Đã lưu cả bộ vào thư viện'
                : addingPack
                  ? 'Đang thêm…'
                  : `Thêm ${missingInPack} từ mới vào thư viện`}
            </button>
          </div>

          {/* Preset words list */}
          <div className="space-y-3">
            {activePack.words.map((item) => {
              const saved = isSavedWord(item.word);
              const busy = addingWord === item.word;
              return (
                <article
                  key={item.word}
                  className="flex flex-col justify-between gap-3 rounded-2xl border border-line bg-surface p-4 sm:flex-row sm:items-start"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-baseline gap-2">
                      <h3 className="font-display text-lg font-bold text-ink">{item.word}</h3>
                      <span className="text-sm text-ink-soft">— {item.meaning}</span>
                    </div>
                    <p className="text-sm italic text-ink-soft">“{item.example}”</p>
                    {item.collocations.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {item.collocations.map((col) => (
                          <span key={col} className="rounded-full bg-page px-2.5 py-0.5 text-xs text-ink-soft">
                            {col}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="shrink-0">
                    {saved ? (
                      <span className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700">
                        <Check className="h-3.5 w-3.5" aria-hidden="true" />
                        Đã có trong thư viện
                      </span>
                    ) : (
                      <button
                        type="button"
                        disabled={busy || addingPack}
                        onClick={() => void addPresetWord(item)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-blush-200 bg-blush-50 px-3.5 py-1.5 text-xs font-semibold text-blush-700 hover:bg-blush-100 disabled:opacity-60"
                      >
                        <BookmarkPlus className="h-3.5 w-3.5" aria-hidden="true" />
                        {busy ? 'Đang thêm…' : 'Thêm vào thư viện'}
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
};
