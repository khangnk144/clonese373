import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Loader2, RotateCw } from 'lucide-react';
import type { TraceEvent } from '../../types';
import type { WritingAttempt, WritingAttemptResult, WritingItemView } from '../../types/usecases';
import { api, ApiError } from '../../services/api-client';
import { WritingItemPicker, type PickerFilters } from '../writing/WritingItemPicker';
import { WritingPromptCard } from '../writing/WritingPromptCard';
import { WritingEditor } from '../writing/WritingEditor';
import { WritingResult } from '../writing/WritingResult';
import { LexisIntake } from '../LexisIntake';
import { PanelFromAttempt } from '../panel/PanelFromAttempt';
import { WritingTracePanel } from '../writing/WritingTracePanel';

const errorText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : 'Có lỗi không xác định. Hãy thử lại.';

export const UC02WritingGrader: React.FC = () => {
  const [items, setItems] = useState<WritingItemView[] | null>(null);
  const [loadError, setLoadError] = useState('');
  const [filters, setFilters] = useState<PickerFilters>({ task: 'task1', question: '' });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [essay, setEssay] = useState('');
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState<WritingAttempt | null>(null);
  const [events, setEvents] = useState<TraceEvent[]>([]);
  const [error, setError] = useState('');
  // The failed attempt (502): saved on the server, so Retry re-runs only the model.
  const [failed, setFailed] = useState<WritingAttempt | null>(null);

  const loadBank = useCallback(() => {
    setLoadError('');
    api
      .writingBank()
      .then((rows) => {
        setItems(rows);
        setSelectedId((cur) => cur ?? rows.find((r) => r.task_type === 'task1')?.item_id ?? rows[0]?.item_id ?? null);
      })
      .catch((e) => setLoadError(errorText(e)));
  }, []);

  useEffect(loadBank, [loadBank]);

  const item = items?.find((i) => i.item_id === selectedId) ?? null;
  const assessment = attempt?.assessment ?? null;

  const clearResult = () => {
    setAttempt(null);
    setFailed(null);
    setEvents([]);
    setError('');
  };

  // A graded essay is already shown in the result, so only unsent text needs a warning.
  const confirmDiscard = () =>
    !essay.trim() || !!assessment || window.confirm('Bài đang viết sẽ mất khi đổi đề. Bạn vẫn muốn đổi đề?');

  const switchTo = (id: string | null) => {
    setSelectedId(id);
    setEssay('');
    clearResult();
  };

  const selectItem = (id: string) => {
    if (id === selectedId || !confirmDiscard()) return;
    switchTo(id);
  };

  // Changing a filter that excludes the selected item moves the selection to the first match.
  const changeFilters = (next: PickerFilters) => {
    const matches = (i: WritingItemView) =>
      i.task_type === next.task && (!next.question || i.question_type === next.question);
    if (item && !matches(item)) {
      if (!confirmDiscard()) return;
      switchTo(items?.find(matches)?.item_id ?? null);
    }
    setFilters(next);
  };

  const finish = (res: WritingAttemptResult) => {
    setEvents(res.events);
    if (res.attempt.assessment) {
      setAttempt(res.attempt);
      setFailed(null);
    } else {
      setFailed(res.attempt);
      setError(res.attempt.error ?? 'Chưa có kết quả chấm. Bài đã được lưu, bạn có thể thử lại.');
    }
  };

  const run = async (call: () => Promise<WritingAttemptResult>) => {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      finish(await call());
    } catch (e) {
      setError(errorText(e));
      if (e instanceof ApiError && e.status === 502 && e.attempt) {
        const saved = e.attempt;
        setFailed(saved);
        api.writingTrace(saved.attempt_id).then(setEvents).catch(() => setEvents([]));
      }
    } finally {
      setBusy(false);
    }
  };

  const submit = () => {
    if (!item) return;
    clearResult();
    void run(() => api.writingSubmit(item.item_id, essay));
  };
  const retry = () => failed && void run(() => api.writingRetry(failed.attempt_id));

  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
      <div className="bg-gradient-to-r from-[#FFF0F6] via-white to-[#FFF5F9] border border-[#FFE0EC] rounded-3xl p-6 shadow-sm space-y-1">
        <h1 className="text-xl sm:text-2xl font-extrabold text-[#5B2B3F]">
          Chấm Writing Task 1/2 theo Band Descriptors có dẫn chứng
        </h1>
        <p className="text-xs sm:text-sm text-[#8B6275]">
          Agent tra cứu band descriptors, chấm 4 tiêu chí kèm trích dẫn nguyên văn từ bài làm của bạn. Điểm chỉ là ước
          lượng để luyện tập.
        </p>
      </div>

      {loadError && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between gap-3">
          <span>{loadError}</span>
          <button type="button" onClick={loadBank} className="px-3 py-1.5 rounded-xl bg-white border border-rose-200 font-bold">
            Tải lại
          </button>
        </div>
      )}
      {!items && !loadError && (
        <p className="text-xs text-[#8B6275] flex items-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin" /> Đang tải kho đề...
        </p>
      )}

      {items && (
        <WritingItemPicker
          items={items}
          filters={filters}
          onFilters={changeFilters}
          selectedId={selectedId}
          onSelect={selectItem}
          disabled={busy}
        />
      )}

      {item && (
        <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
          <WritingPromptCard item={item} />
          {assessment ? (
            <button
              type="button"
              onClick={() => {
                clearResult();
                setEssay('');
              }}
              className="px-4 py-2 rounded-xl border border-[#FFCCD9] text-xs font-bold text-[#E04A86] hover:bg-[#FFF0F6]"
            >
              Viết bài mới cho đề này
            </button>
          ) : (
            <WritingEditor essay={essay} onChange={setEssay} minWords={item.min_words} submitting={busy} onSubmit={submit} />
          )}
        </div>
      )}

      {error && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-800 space-y-2">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /> <span>{error}</span>
          </div>
          {failed && (
            <>
              <p className="text-[#8B6275]">Bài làm của bạn đã được lưu trên máy chủ; thử lại sẽ không cần nộp lại.</p>
              <button
                type="button"
                onClick={retry}
                disabled={busy}
                className="px-4 py-2 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-60 text-white font-bold flex items-center gap-1.5"
              >
                {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <RotateCw className="w-4 h-4" />} Thử chấm lại
              </button>
            </>
          )}
        </div>
      )}

      {assessment && <WritingResult key={attempt?.attempt_id} assessment={assessment} />}
      {assessment && attempt && <LexisIntake kind="writing" id={attempt.attempt_id} />}
      {assessment && attempt && (
        <PanelFromAttempt
          key={attempt.attempt_id}
          attemptId={attempt.attempt_id}
          held={!!assessment.band_review?.band_hidden}
        />
      )}
      {events.length > 0 && <WritingTracePanel events={events} />}
    </div>
  );
};
