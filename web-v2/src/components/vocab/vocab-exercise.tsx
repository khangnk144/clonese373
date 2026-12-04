import React, { useCallback, useEffect, useState } from 'react';
import { api, ApiError } from '@legacy/services/api-client';
import type { SrsNext, SrsReviewResult } from '@legacy/types';
import { SrsTracePanel } from '@legacy/components/SrsTracePanel';
import { PippiMascot } from '@legacy/components/PippiMascot';
import { VerdictChip } from './verdict-chip';
import { ANSWER_MAX_LENGTH, formatDueDate, vocabCard, vocabInput, vocabMessage, vocabPrimaryBtn } from './vocab-shared';

interface Props {
  onChanged: () => void;
  onGoToFlashcards: () => void;
  onGoToAdd: () => void;
}

const linkBtn = 'font-semibold text-blush-600 underline underline-offset-2 hover:text-blush-700';

export const VocabExercise: React.FC<Props> = ({ onChanged, onGoToFlashcards, onGoToAdd }) => {
  const [step, setStep] = useState<SrsNext | null>(null);
  const [answer, setAnswer] = useState('');
  const [result, setResult] = useState<SrsReviewResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failedRun, setFailedRun] = useState<string | undefined>();

  const load = useCallback(() => {
    // Drop the old question first so it can't be answered (and graded) a second time while the next one loads.
    setStep(null);
    setResult(null);
    setFailedRun(undefined);
    setAnswer('');
    setError(null);
    api.srsNext().then(setStep).catch((e) => setError(vocabMessage(e)));
  }, []);
  useEffect(load, [load]);

  const submit = async () => {
    if (!step?.question || busy || !answer.trim()) return;
    setBusy(true);
    setError(null);
    setFailedRun(undefined);
    try {
      setResult(await api.srsReview(step.question.card_id, step.question.kind, answer));
      onChanged();
    } catch (e) {
      setError(vocabMessage(e));
      setFailedRun(e instanceof ApiError ? e.runId : undefined);
    } finally {
      setBusy(false);
    }
  };

  if (error && !step) return <p role="alert" className="text-sm text-red-800">{error}</p>;
  if (!step) return <p className="text-sm text-ink-soft">Đang tải…</p>;
  if (step.done && !result)
    return (
      <div className={`${vocabCard} p-8 text-center space-y-2`}>
        <PippiMascot size={64} className="mx-auto" />
        <p className="font-display text-lg font-bold text-ink">Hôm nay bạn đã ôn xong!</p>
        <p className="text-sm text-ink-soft">
          Xem lại ở <button type="button" className={linkBtn} onClick={onGoToFlashcards}>Flashcards</button> hoặc{' '}
          <button type="button" className={linkBtn} onClick={onGoToAdd}>Thêm từ</button> mới.
        </p>
      </div>
    );

  const q = step.question;
  const runId = result?.run_id ?? failedRun;
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key !== 'Enter') return;
    if (q?.kind === 'use' && !(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    void submit();
  };

  return (
    <section className="space-y-4" aria-label="Bài tập ôn từ">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-xl font-bold text-ink">Bài tập ôn từ</h2>
        {/* After grading, the server's fresh count wins over the one fetched with the question. */}
        <span className="text-sm text-ink-soft tabular-nums">Còn {result?.remaining ?? step.remaining} câu đến hạn</span>
      </div>
      <p className="text-sm text-ink-soft">
        Agent chấm câu trả lời, lịch ôn do SM-2 tính trên máy chủ.
      </p>
      <div className={`${vocabCard} p-6 space-y-4`}>
        {q && !result && (
          <>
            <span className="inline-block rounded-full bg-lavender-100 px-3 py-1 text-xs font-semibold text-lavender-600">
              {q.kind === 'fill' ? 'Điền từ còn thiếu' : 'Đặt câu với từ'}
            </span>
            <p className="text-xl font-semibold leading-relaxed text-ink">{q.prompt}</p>
            <p className="text-sm text-ink-soft">{q.hint} · {q.instruction}</p>
            <label className="block">
              <span className="sr-only">Câu trả lời của bạn</span>
              {q.kind === 'use' ? (
                <textarea className={vocabInput} rows={3} maxLength={ANSWER_MAX_LENGTH} value={answer} onChange={(e) => setAnswer(e.target.value)}
                  onKeyDown={onKey} placeholder="Câu trả lời của bạn (Ctrl+Enter để gửi)" autoFocus />
              ) : (
                <input className={vocabInput} maxLength={ANSWER_MAX_LENGTH} value={answer} onChange={(e) => setAnswer(e.target.value)}
                  onKeyDown={onKey} placeholder="Câu trả lời của bạn" autoFocus />
              )}
            </label>
            <button type="button" className={vocabPrimaryBtn} disabled={busy || !answer.trim()} onClick={() => void submit()}>
              {busy ? 'Agent đang chấm…' : 'Kiểm tra'}
            </button>
          </>
        )}
        {result && (
          <>
            <VerdictChip label={result.label} />
            <p className="text-ink">{result.feedback}</p>
            <p className="text-sm text-ink-soft">Ví dụ: <em>{result.example}</em></p>
            <p className="text-sm text-ink-soft">
              Ôn lại «{result.word}» vào <b className="tabular-nums">{formatDueDate(result.card.due_date)}</b> (sau {result.card.interval} ngày).
            </p>
            <button type="button" className={vocabPrimaryBtn} onClick={load} autoFocus>
              {result.remaining > 0 ? `Câu tiếp theo (${result.remaining})` : 'Hoàn thành'}
            </button>
          </>
        )}
        {error && <p role="alert" className="text-sm text-red-800">{error}</p>}
      </div>
      {runId && <SrsTracePanel runId={runId} />}
    </section>
  );
};
