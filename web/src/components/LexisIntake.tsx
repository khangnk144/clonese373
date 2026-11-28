import React, { useEffect, useState } from 'react';
import { BookPlus } from 'lucide-react';
import type { LexisCandidate } from '../types';
import { api, ApiError } from '../services/api-client';

type Status = 'idle' | 'adding' | 'added' | 'duplicate' | 'error';

const message = (e: unknown) => (e instanceof ApiError || e instanceof Error ? e.message : 'Có lỗi xảy ra.');

interface Props {
  /** UC-02: attempt id; UC-03: session id. */
  kind: 'writing' | 'speaking';
  id: string;
}

/**
 * UC-06 intake: lexis suggestions from a finished UC-02/UC-03 result. The learner confirms the
 * word (editable) and adds it as a card with their own sentence as context.
 */
export const LexisIntake: React.FC<Props> = ({ kind, id }) => {
  const [items, setItems] = useState<LexisCandidate[] | null>(null);
  const [words, setWords] = useState<string[]>([]);
  const [status, setStatus] = useState<Status[]>([]);
  const [notes, setNotes] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const load = kind === 'writing' ? api.writingLexisCandidates(id) : api.sessionLexisCandidates(id);
    load
      .then((r) => {
        if (!alive) return;
        setItems(r.candidates);
        setWords(r.candidates.map((c) => c.word ?? ''));
        setStatus(r.candidates.map(() => 'idle'));
      })
      .catch((e) => alive && setError(message(e)));
    return () => {
      alive = false;
    };
  }, [kind, id]);

  const mark = (i: number, s: Status, note = '') => {
    setStatus((prev) => prev.map((v, j) => (j === i ? s : v)));
    setNotes((prev) => {
      const next = [...prev];
      next[i] = note;
      return next;
    });
  };

  const add = async (i: number) => {
    const item = items?.[i];
    const word = words[i]?.trim();
    if (!item || !word) return;
    mark(i, 'adding');
    try {
      await api.srsAddCard({ word, context: item.context ?? undefined, source: item.source });
      mark(i, 'added');
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) mark(i, 'duplicate');
      else mark(i, 'error', message(e));
    }
  };

  if (error) return <p className="text-xs text-red-800">{error}</p>;
  if (!items || items.length === 0) return null;

  return (
    <section className="space-y-3 rounded-2xl border border-[#FFE0EC] bg-white p-4" aria-label="Thêm từ vựng vào thẻ">
      <h3 className="font-extrabold text-sm text-[#5B2B3F] flex items-center gap-2">
        <BookPlus className="w-4 h-4 text-[#E04A86]" /> Từ vựng gợi ý từ bài này
      </h3>
      <ul className="space-y-3">
        {items.map((item, i) => (
          <li key={i} className="space-y-1.5 text-xs text-[#5B2B3F]">
            {item.original && (
              <p>
                <span className="line-through text-[#8B6275]">{item.original}</span> → <strong>{item.suggestion}</strong>
                {item.reason ? <span className="text-[#8B6275]"> · {item.reason}</span> : null}
              </p>
            )}
            {item.quote && <p className="italic font-serif">"{item.quote}"</p>}
            {item.context && <p className="text-[11px] text-[#8B6275]">Câu của bạn: {item.context}</p>}
            <div className="flex flex-wrap items-center gap-2">
              <input
                value={words[i] ?? ''}
                maxLength={60}
                onChange={(e) => setWords((prev) => prev.map((v, j) => (j === i ? e.target.value : v)))}
                aria-label="Từ hoặc cụm từ đưa vào thẻ"
                className="rounded-xl border border-[#FFCCD9] bg-[#FFFDFE] px-3 py-1.5 text-sm"
              />
              <button
                type="button"
                onClick={() => add(i)}
                disabled={status[i] === 'adding' || status[i] === 'added' || !(words[i] ?? '').trim()}
                className="px-3 py-1.5 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-60 text-white text-xs font-bold"
              >
                Thêm vào thẻ từ vựng
              </button>
              {status[i] === 'added' && <span className="text-emerald-700">đã thêm</span>}
              {status[i] === 'duplicate' && <span className="text-amber-800">đã có trong bộ thẻ</span>}
              {status[i] === 'error' && <span className="text-red-800">{notes[i] || 'lỗi'}</span>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
};
