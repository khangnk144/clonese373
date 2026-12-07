import React, { useCallback, useEffect, useState } from 'react';
import type { SrsAddedCard, SrsCard, SrsNext, SrsReviewResult, SrsStats } from '../types';
import { api, ApiError } from '../services/api-client';
import { AccountSummaryCard } from './AccountSummaryCard';
import { SrsTracePanel } from './SrsTracePanel';
import { SrsTopicPicker } from './SrsTopicPicker';

type Tab = 'review' | 'add' | 'cards';

const card = 'bg-white border border-[#FFE0EC] rounded-3xl shadow-[0_4px_20px_-2px_rgba(224,74,134,0.08)]';
const primary =
  'px-5 py-2.5 rounded-2xl bg-gradient-to-br from-[#FF6FA5] to-[#E04A86] text-white text-sm font-bold shadow-sm hover:opacity-95 active:scale-95 transition disabled:opacity-60';
const input =
  'w-full rounded-xl border border-[#FFCCD9] bg-[#FFFDFE] px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#FFCCE1] focus:border-[#FF6FA5]';

const LABEL: Record<SrsReviewResult['label'], { text: string; cls: string }> = {
  correct: { text: 'Chính xác', cls: 'bg-[#E8F5E9] text-[#2E7D32]' },
  minor_typo: { text: 'Gần đúng', cls: 'bg-[#FFF3D6] text-[#8F4E00]' },
  wrong: { text: 'Chưa đúng', cls: 'bg-[#FDE8EE] text-[#B3264F]' },
};

const message = (e: unknown) => (e instanceof ApiError || e instanceof Error ? e.message : 'Có lỗi xảy ra.');

export const VocabScreen: React.FC<{ onNavigateToProgress: () => void }> = ({ onNavigateToProgress }) => {
  const [tab, setTab] = useState<Tab>('review');
  // Đang tạo thẻ hàng loạt: chuyển tab sẽ huỷ giao diện và làm mất trạng thái từng từ.
  const [locked, setLocked] = useState(false);
  const [stats, setStats] = useState<SrsStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refreshStats = useCallback(() => {
    api.srsStats().then(setStats).catch((e) => setError(message(e)));
  }, []);
  useEffect(refreshStats, [refreshStats]);

  const tabs: [Tab, string][] = [
    ['review', '🌸 Ôn tập'],
    ['add', '➕ Thêm từ'],
    ['cards', '🗂️ Thẻ của tôi'],
  ];

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 space-y-5">
      <div className="rounded-3xl border border-[#FFE0EC] bg-gradient-to-r from-[#FFF5F9] via-[#FFEBF3] to-[#FFF0F5] p-6">
        <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_220px] sm:items-start">
          <div>
            <span className="inline-block text-xs font-semibold px-3 py-1 rounded-full bg-white/80 border border-[#FFCCD9] text-[#E04A86]">
              📚 Ôn từ vựng lặp ngắt quãng
            </span>
            <h1 className="mt-2 text-2xl font-extrabold text-[#5B2B3F]">
              Ôn từ vựng với <span className="text-[#E04A86]">SM-2</span>
            </h1>
            <p className="text-sm text-[#8B6275]">
              Lịch ôn do máy chủ tính bằng thuật toán SM-2 (không do LLM tính). Thẻ lưu bền vững qua các lần mở app.
            </p>
          </div>
          <AccountSummaryCard
            description="Theo dõi kết quả và hoạt động học tập của bạn."
            actionLabel="Thống kê kết quả"
            onActionClick={onNavigateToProgress}
          />
        </div>
        {stats && (
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
            {[
              ['Đến hạn', stats.due],
              ['Tổng thẻ', stats.total],
              ['Thẻ mới', stats.new],
              ['Đã thuộc (≥21 ngày)', stats.mature],
            ].map(([label, value]) => (
              <div key={label} className="rounded-2xl bg-white/80 border border-[#FFE0EC] py-2">
                <div className="text-xl font-extrabold text-[#E04A86]">{value}</div>
                <div className="text-[11px] text-[#8B6275]">{label}</div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="flex gap-2">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            disabled={locked}
            onClick={() => setTab(id)}
            className={`px-4 py-2 rounded-2xl text-sm font-bold border transition ${
              tab === id
                ? 'bg-[#FFE0EC] border-[#FF6FA5] text-[#E04A86]'
                : 'bg-white border-[#FFE0EC] text-[#8B6275] hover:bg-[#FFF0F5]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && <p className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2">{error}</p>}

      {tab === 'review' && <ReviewTab onChanged={refreshStats} />}
      {tab === 'add' && <AddTab onChanged={refreshStats} onLock={setLocked} />}
      {tab === 'cards' && <CardsTab onChanged={refreshStats} />}
    </div>
  );
};

const ReviewTab: React.FC<{ onChanged: () => void }> = ({ onChanged }) => {
  const [step, setStep] = useState<SrsNext | null>(null);
  const [answer, setAnswer] = useState('');
  const [result, setResult] = useState<SrsReviewResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failedRun, setFailedRun] = useState<string | undefined>();

  const load = useCallback(() => {
    setResult(null);
    setFailedRun(undefined);
    setAnswer('');
    setError(null);
    api.srsNext().then(setStep).catch((e) => setError(message(e)));
  }, []);
  useEffect(load, [load]);

  const submit = async () => {
    if (!step?.question || busy) return;
    setBusy(true);
    setError(null);
    setFailedRun(undefined);
    try {
      setResult(await api.srsReview(step.question.card_id, step.question.kind, answer));
      onChanged();
    } catch (e) {
      setError(message(e));
      setFailedRun(e instanceof ApiError ? e.runId : undefined);
    } finally {
      setBusy(false);
    }
  };

  if (error && !step) return <p className="text-sm text-red-700">{error}</p>;
  if (!step) return <p className="text-sm text-[#8B6275]">Đang tải…</p>;
  if (step.done && !result)
    return (
      <div className={`${card} p-8 text-center space-y-2`}>
        <div className="text-4xl">🎉</div>
        <p className="font-bold text-[#5B2B3F]">Hôm nay bạn đã ôn xong!</p>
        <p className="text-sm text-[#8B6275]">Không còn thẻ đến hạn. Thêm từ mới hoặc quay lại vào ngày mai.</p>
      </div>
    );

  const q = step.question;
  return (
    <div className={`${card} p-6 space-y-4`}>
      {q && !result && (
        <>
          <div className="flex items-center justify-between text-xs text-[#8B6275]">
            <span className="font-semibold">{q.kind === 'fill' ? 'Điền từ còn thiếu' : 'Đặt câu'}</span>
            <span>Còn {step.remaining} thẻ đến hạn</span>
          </div>
          <p className="text-lg font-semibold text-[#5B2B3F] leading-relaxed">{q.prompt}</p>
          <p className="text-sm text-[#8B6275]">
            {q.hint} · {q.instruction}
          </p>
          <input
            className={input}
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && answer.trim() && void submit()}
            placeholder="Câu trả lời của bạn"
            autoFocus
          />
          <button className={primary} disabled={busy || !answer.trim()} onClick={() => void submit()}>
            {busy ? 'Đang chấm…' : 'Kiểm tra'}
          </button>
        </>
      )}
      {result && (
        <>
          <span className={`inline-block text-xs font-bold px-3 py-1 rounded-full ${LABEL[result.label].cls}`}>
            {LABEL[result.label].text}
          </span>
          <p className="text-[#5B2B3F]">{result.feedback}</p>
          <p className="text-sm text-[#8B6275]">
            Ví dụ: <em>{result.example}</em>
          </p>
          <p className="text-sm text-[#8B6275]">
            Ôn lại «{result.word}» vào <b>{result.card.due_date}</b> (sau {result.card.interval} ngày).
          </p>
          <button className={primary} onClick={load}>
            {result.remaining > 0 ? `Câu tiếp theo (${result.remaining})` : 'Hoàn thành'}
          </button>
        </>
      )}
      {error && <p className="text-sm text-red-700">{error}</p>}
      {(result?.run_id ?? failedRun) && <SrsTracePanel runId={(result?.run_id ?? failedRun)!} />}
    </div>
  );
};

const AddTab: React.FC<{ onChanged: () => void; onLock: (locked: boolean) => void }> = ({ onChanged, onLock }) => {
  const [mode, setMode] = useState<'word' | 'topic'>('word');
  const [creating, setCreating] = useState(false);
  const setBusy = (busy: boolean) => {
    setCreating(busy);
    onLock(busy);
  };
  const modes: ['word' | 'topic', string][] = [
    ['word', 'Nhập từ'],
    ['topic', 'Theo chủ đề'],
  ];
  return (
    <div className={`${card} p-6 space-y-4`}>
      <div className="flex gap-2">
        {modes.map(([id, label]) => (
          <button
            key={id}
            disabled={creating}
            onClick={() => setMode(id)}
            className={`px-3 py-1.5 rounded-full text-xs font-bold border transition ${
              mode === id
                ? 'bg-[#FFE0EC] border-[#FF6FA5] text-[#E04A86]'
                : 'bg-white border-[#FFE0EC] text-[#8B6275] hover:bg-[#FFF0F5]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      {mode === 'word' ? <AddWordForm onChanged={onChanged} /> : <SrsTopicPicker onChanged={onChanged} onBusyChange={setBusy} />}
    </div>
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
      setError(message(e));
      setRunId(e instanceof ApiError ? e.runId : undefined);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <label className="block text-sm font-semibold text-[#5B2B3F]">
        Từ hoặc cụm từ
        <input className={`${input} mt-1`} value={word} onChange={(e) => setWord(e.target.value)} placeholder="mitigate" />
      </label>
      <label className="block text-sm font-semibold text-[#5B2B3F]">
        Câu bạn đã viết (tuỳ chọn, từ lỗi lexis trong bài)
        <textarea
          className={`${input} mt-1`}
          rows={2}
          value={context}
          onChange={(e) => setContext(e.target.value)}
          placeholder="We must mitigate to the climate change."
        />
      </label>
      <label className="flex items-center gap-2 text-sm text-[#8B6275]">
        <input type="checkbox" checked={manual} onChange={(e) => setManual(e.target.checked)} />
        Tự nhập nghĩa và câu ví dụ (không gọi model)
      </label>
      {manual && (
        <div className="space-y-3">
          <input className={input} value={meaning} onChange={(e) => setMeaning(e.target.value)} placeholder="Nghĩa tiếng Việt" />
          <input className={input} value={example} onChange={(e) => setExample(e.target.value)} placeholder="Câu ví dụ có chứa từ đích" />
        </div>
      )}
      <button className={primary} disabled={busy || !word.trim() || (manual && (!meaning.trim() || !example.trim()))} onClick={() => void submit()}>
        {busy ? 'Đang tạo thẻ…' : 'Tạo thẻ'}
      </button>
      {error && <p className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2">{error}</p>}
      {added && (
        <div className="rounded-2xl bg-[#E8F5E9] border border-[#C8E6C9] p-4 text-sm text-[#1B5E20] space-y-1">
          <p className="font-bold">Đã thêm thẻ «{added.word}» — {added.meaning}</p>
          <p>
            <em>{added.example}</em>
          </p>
          {added.collocations.length > 0 && <p>Collocation: {added.collocations.join(' · ')}</p>}
        </div>
      )}
      {runId && <SrsTracePanel runId={runId} />}
    </div>
  );
};

const CardsTab: React.FC<{ onChanged: () => void }> = ({ onChanged }) => {
  const [cards, setCards] = useState<SrsCard[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.srsCards().then(setCards).catch((e) => setError(message(e)));
  }, []);
  useEffect(load, [load]);

  const remove = async (c: SrsCard) => {
    if (!window.confirm(`Xoá thẻ «${c.word}»?`)) return;
    try {
      await api.srsDeleteCard(c.card_id);
      load();
      onChanged();
    } catch (e) {
      setError(message(e));
    }
  };

  if (error) return <p className="text-sm text-red-700">{error}</p>;
  if (!cards) return <p className="text-sm text-[#8B6275]">Đang tải…</p>;
  if (!cards.length) return <p className="text-sm text-[#8B6275]">Chưa có thẻ nào. Hãy thêm từ ở tab “Thêm từ”.</p>;
  return (
    <div className="space-y-2">
      {cards.map((c) => (
        <div key={c.card_id} className={`${card} px-5 py-3 flex items-start justify-between gap-3`}>
          <div className="min-w-0">
            <p className="font-bold text-[#5B2B3F]">
              {c.word} <span className="font-normal text-[#8B6275]">— {c.meaning}</span>
            </p>
            <p className="text-xs text-[#8B6275] truncate">{c.example}</p>
            <p className="text-[11px] text-[#8B6275] mt-1">
              Ôn tiếp: <b>{c.due_date}</b> · khoảng cách {c.interval} ngày · EF {c.ease} · sai {c.lapses} lần
            </p>
          </div>
          <button
            onClick={() => void remove(c)}
            className="text-xs text-[#B3264F] hover:underline shrink-0"
          >
            Xoá
          </button>
        </div>
      ))}
    </div>
  );
};
