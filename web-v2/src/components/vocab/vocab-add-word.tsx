import React, { useState } from 'react';
import { api, ApiError } from '@legacy/services/api-client';
import type { SrsAddedCard } from '@legacy/types';
import { SrsTracePanel } from '@legacy/components/SrsTracePanel';
import { SrsTopicPicker } from '@legacy/components/SrsTopicPicker';
import { vocabCard, vocabInput, vocabMessage, vocabPrimaryBtn } from './vocab-shared';

const MODES: ['word' | 'topic', string][] = [
  ['word', 'Nhập từ'],
  ['topic', 'Theo chủ đề'],
];

export const VocabAddWord: React.FC<{ onChanged: () => void; onLock: (locked: boolean) => void }> = ({ onChanged, onLock }) => {
  const [mode, setMode] = useState<'word' | 'topic'>('word');
  const [creating, setCreating] = useState(false);
  const setBusy = (busy: boolean) => {
    setCreating(busy);
    onLock(busy);
  };
  return (
    <section className={`${vocabCard} p-6 space-y-4`} aria-label="Thêm từ">
      <div className="flex gap-2" role="group" aria-label="Cách thêm từ">
        {MODES.map(([id, label]) => (
          <button
            key={id}
            type="button"
            disabled={creating}
            aria-pressed={mode === id}
            onClick={() => setMode(id)}
            className={`rounded-full px-4 py-1.5 text-sm font-semibold transition disabled:opacity-60 ${
              mode === id ? 'bg-blush-50 text-blush-600 border border-blush-200' : 'bg-cream-100 text-ink hover:bg-cream-200 border border-transparent'
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      {mode === 'word' ? <AddWordForm onChanged={onChanged} /> : <SrsTopicPicker onChanged={onChanged} onBusyChange={setBusy} />}
    </section>
  );
};

const AddWordForm: React.FC<{ onChanged: () => void }> = ({ onChanged }) => {
  const [word, setWord] = useState('');
  const [context, setContext] = useState('');
  const [manual, setManual] = useState(false);
  const [meaning, setMeaning] = useState('');
  const [example, setExample] = useState('');
  const [busy, setBusy] = useState(false);
  const [added, setAdded] = useState<SrsAddedCard | null>(null);
  const [runId, setRunId] = useState<string | undefined>();
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setBusy(true);
    setError(null);
    setAdded(null);
    setRunId(undefined);
    try {
      const created = await api.srsAddCard({
        word: word.trim(),
        context: context.trim() || undefined,
        source: context.trim() ? 'writing_lexis' : 'manual',
        ...(manual ? { meaning: meaning.trim(), example: example.trim() } : {}),
      });
      setAdded(created);
      setRunId(created.run_id);
      setWord('');
      setContext('');
      onChanged();
    } catch (e) {
      setError(vocabMessage(e));
      setRunId(e instanceof ApiError ? e.runId : undefined);
    } finally {
      setBusy(false);
    }
  };

  const label = 'block text-sm font-semibold text-ink';
  const field = `${vocabInput} mt-1 font-normal`;
  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <label className={label}>
        Từ hoặc cụm từ
        <input className={field} value={word} onChange={(e) => setWord(e.target.value)} placeholder="mitigate" />
      </label>
      <label className={label}>
        Câu bạn đã viết (tuỳ chọn, từ lỗi lexis trong bài)
        <textarea className={field} rows={2} value={context} onChange={(e) => setContext(e.target.value)}
          placeholder="We must mitigate to the climate change." />
      </label>
      <label className="flex items-center gap-2 text-sm text-ink-soft">
        <input type="checkbox" className="accent-blush-600" checked={manual} onChange={(e) => setManual(e.target.checked)} />
        Tự nhập nghĩa và câu ví dụ (không gọi model)
      </label>
      {manual && (
        <div className="space-y-3">
          <label className={label}>
            Nghĩa tiếng Việt
            <input className={field} value={meaning} onChange={(e) => setMeaning(e.target.value)} />
          </label>
          <label className={label}>
            Câu ví dụ có chứa từ đích
            <input className={field} value={example} onChange={(e) => setExample(e.target.value)} />
          </label>
        </div>
      )}
      <button type="submit" className={vocabPrimaryBtn} disabled={busy || !word.trim() || (manual && (!meaning.trim() || !example.trim()))}>
        {busy ? 'Đang tạo thẻ…' : 'Tạo thẻ'}
      </button>
      {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      {added && (
        <div role="status" className="rounded-2xl border border-line bg-cream-100 p-4 text-sm text-ink space-y-2">
          <p className="font-display text-base font-bold">Đã thêm thẻ «{added.word}»</p>
          <p><span className="font-semibold">Định nghĩa:</span> {added.meaning}</p>
          <p><span className="font-semibold">Ví dụ:</span> <em>{added.example}</em></p>
          {added.collocations.length > 0 && (
            <ul className="flex flex-wrap gap-1.5">
              {added.collocations.map((c) => (
                <li key={c} className="rounded-full bg-lavender-100 px-2.5 py-0.5 text-xs text-lavender-600">{c}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {runId && <SrsTracePanel runId={runId} />}
    </form>
  );
};
