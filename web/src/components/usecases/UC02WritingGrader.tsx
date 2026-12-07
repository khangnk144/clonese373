import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, ArrowLeft, Loader2, RotateCw } from 'lucide-react';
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

interface UC02WritingGraderProps {
  embedded?: boolean;
  initialItem?: WritingItemView;
  onBackToCatalog?: () => void;
  onDraftChange?: (hasDraft: boolean) => void;
}

export const UC02WritingGrader: React.FC<UC02WritingGraderProps> = ({
  embedded = false,
  initialItem,
  onBackToCatalog,
  onDraftChange,
}) => {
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
    if (initialItem) {
      setItems([initialItem]);
      setFilters({ task: initialItem.task_type, question: initialItem.question_type });
      setSelectedId(initialItem.item_id);
      return;
    }
    api
      .writingBank()
      .then((rows) => {
        setItems(rows);
        setSelectedId((cur) => cur ?? rows.find((r) => r.task_type === 'task1')?.item_id ?? rows[0]?.item_id ?? null);
      })
      .catch((e) => setLoadError(errorText(e)));
  }, [initialItem]);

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
    onDraftChange?.(false);
    clearResult();
  };

  const updateEssay = (value: string) => {
    setEssay(value);
    onDraftChange?.(!!value.trim());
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
    onDraftChange?.(false);
    void run(() => api.writingSubmit(item.item_id, essay));
  };
  const retry = () => failed && void run(() => api.writingRetry(failed.attempt_id));

  return (
    <div className={embedded ? 'space-y-6' : 'max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-6'}>
      {!embedded && (
        <div className="space-y-1">
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#45303F]">Luyện Writing</h1>
          <p className="text-sm sm:text-base text-[#75606F]">
            AI chấm bài theo 4 tiêu chí của band descriptors và trích nguyên văn câu trong bài làm dẫn chứng. Điểm chỉ là
            ước lượng để luyện tập.
          </p>
        </div>
      )}

      {embedded && onBackToCatalog && (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => {
              if (onDraftChange || confirmDiscard()) onBackToCatalog();
            }}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#F3E3E3] bg-white px-3 py-2 text-sm font-semibold text-[#45303F] hover:bg-[#FFF5F8] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Chọn dạng đề khác
          </button>
        </div>
      )}

      {loadError && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-sm text-rose-800 flex items-center justify-between gap-3">
          <span>{loadError}</span>
          <button type="button" onClick={loadBank} className="px-3 py-1.5 rounded-xl bg-white border border-rose-200 font-semibold">
            Tải lại
          </button>
        </div>
      )}
      {!items && !loadError && (
        <p className="text-sm text-[#75606F] flex items-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin" /> Đang tải kho đề...
        </p>
      )}

      {items && !embedded && (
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
        <div className="bg-white border border-[#F3E3E3] rounded-2xl p-5 sm:p-8 space-y-6">
          <WritingPromptCard item={item} />
          {assessment ? (
            <button
              type="button"
              onClick={() => {
                clearResult();
                updateEssay('');
              }}
              className="px-4 py-2 rounded-xl border border-[#F3E3E3] bg-white text-sm font-semibold text-[#C73C78] hover:bg-[#FFF5F8]"
            >
              Viết bài mới cho đề này
            </button>
          ) : (
            <WritingEditor essay={essay} onChange={updateEssay} minWords={item.min_words} submitting={busy} onSubmit={submit} />
          )}
        </div>
      )}

      {error && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-sm text-rose-800 space-y-2">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /> <span>{error}</span>
          </div>
          {failed && (
            <>
              <p className="text-[#75606F]">Bài làm của bạn đã được lưu trên máy chủ; thử lại sẽ không cần nộp lại.</p>
              <button
                type="button"
                onClick={retry}
                disabled={busy}
                className="px-4 py-2 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] disabled:opacity-60 text-white font-semibold flex items-center gap-1.5"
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
