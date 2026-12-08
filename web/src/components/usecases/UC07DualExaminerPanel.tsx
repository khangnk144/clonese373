import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, ArrowLeft, ChevronDown, Loader2, Scale } from 'lucide-react';
import type { TraceEvent } from '../../types';
import type { PanelRun, PanelRunResult, WritingItemView } from '../../types/usecases';
import { api, ApiError } from '../../services/api-client';
import { failedRun, panelApi } from '../../services/panel-api';
import { PANEL_STEPS } from '../../services/panelLabels';
import { previewWordCount } from '../../services/writingLabels';
import { WritingItemPicker, type PickerFilters } from '../writing/WritingItemPicker';
import { WritingPromptCard } from '../writing/WritingPromptCard';
import { PanelResultView } from '../panel/PanelResultView';
import { UC07StaticExamples } from './UC07StaticExamples';

const errorText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : 'Có lỗi không xác định. Hãy thử lại.';

interface UC07DualExaminerPanelProps {
  embedded?: boolean;
  initialItem?: WritingItemView;
  onBackToCatalog?: () => void;
  onDraftChange?: (hasDraft: boolean) => void;
}

/** UC-07: Writing graded by two independent examiners and, past the threshold, a moderator. */
export const UC07DualExaminerPanel: React.FC<UC07DualExaminerPanelProps> = ({
  embedded = false,
  initialItem,
  onBackToCatalog,
  onDraftChange,
}) => {
  const [items, setItems] = useState<WritingItemView[] | null>(null);
  const [loadError, setLoadError] = useState('');
  const [filters, setFilters] = useState<PickerFilters>({ task: 'task2', question: '' });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [essay, setEssay] = useState('');
  const [busy, setBusy] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [outcome, setOutcome] = useState<PanelRunResult | null>(null);
  const [failed, setFailed] = useState<PanelRun | null>(null);
  const [error, setError] = useState('');
  const timer = useRef<number | undefined>(undefined);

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
        setSelectedId((cur) => cur ?? rows.find((r) => r.task_type === 'task2')?.item_id ?? rows[0]?.item_id ?? null);
      })
      .catch((e) => setLoadError(errorText(e)));
  }, [initialItem]);
  useEffect(loadBank, [loadBank]);
  useEffect(() => () => window.clearInterval(timer.current), []);

  const item = items?.find((i) => i.item_id === selectedId) ?? null;
  const words = previewWordCount(essay);
  const result = outcome?.run.result ?? null;

  const clearResult = () => {
    setOutcome(null);
    setFailed(null);
    setError('');
  };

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
  const confirmDiscard = () =>
    !essay.trim() || !!outcome || window.confirm('Bài đang viết sẽ mất khi đổi đề. Bạn vẫn muốn đổi đề?');
  const selectItem = (id: string) => {
    if (id !== selectedId && confirmDiscard()) switchTo(id);
  };
  const changeFilters = (next: PickerFilters) => {
    const matches = (i: WritingItemView) =>
      i.task_type === next.task && (!next.question || i.question_type === next.question);
    if (item && !matches(item)) {
      if (!confirmDiscard()) return;
      switchTo(items?.find(matches)?.item_id ?? null);
    }
    setFilters(next);
  };

  const submit = async () => {
    if (!item || busy) return;
    clearResult();
    onDraftChange?.(false);
    setBusy(true);
    setElapsed(0);
    timer.current = window.setInterval(() => setElapsed((s) => s + 1), 1000);
    try {
      setOutcome(await panelApi.run(item.item_id, essay));
    } catch (e) {
      setError(errorText(e));
      const saved = failedRun(e);
      if (saved) setFailed(saved.run);
    } finally {
      window.clearInterval(timer.current);
      setBusy(false);
    }
  };

  const [events, setEvents] = useState<TraceEvent[]>([]);
  useEffect(() => {
    if (outcome) setEvents(outcome.events);
    else if (failed) panelApi.trace(failed.run_id).then(setEvents).catch(() => setEvents([]));
    else setEvents([]);
  }, [outcome, failed]);

  return (
    <div className={embedded ? 'space-y-6' : 'max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-6'}>
      {!embedded && (
        <div className="space-y-1">
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#45303F]">Hội đồng chấm</h1>
          <p className="text-sm sm:text-base text-[#75606F]">
            Hai giám khảo AI chấm độc lập cùng một bài Writing. Khi điểm lệch nhiều, moderator xem cả hai bản chấm và chốt điểm; nếu vẫn thiếu cơ sở, bài được chuyển giáo viên. Điểm chỉ là ước lượng để luyện tập, không thay thế điểm thi chính thức.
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
          {outcome ? (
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
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="panel-essay" className="text-sm font-semibold text-[#45303F]">
                  Bài làm (viết hoặc dán vào)
                </label>
                <span
                  className={`text-sm font-semibold tabular-nums ${words < item.min_words ? 'text-[#75606F]' : 'text-emerald-700'}`}
                >
                  {words} / {item.min_words} từ (đếm tạm)
                </span>
              </div>
              <textarea
                id="panel-essay"
                value={essay}
                onChange={(e) => updateEssay(e.target.value)}
                disabled={busy}
                rows={14}
                placeholder="Nhập hoặc dán bài viết tại đây..."
                className="w-full p-4 rounded-2xl border border-[#F3E3E3] bg-white focus:outline-none focus:border-[#C73C78] focus:ring-1 focus:ring-[#C73C78] text-sm text-[#45303F] leading-relaxed disabled:opacity-70"
              />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => void submit()}
                  disabled={busy || !essay.trim()}
                  className="px-6 py-2.5 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] disabled:opacity-60 disabled:cursor-not-allowed text-white font-semibold text-sm transition-colors flex items-center gap-2"
                >
                  {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Scale className="w-4 h-4" />}
                  {busy ? 'Hội đồng đang chấm...' : 'Chạy hội đồng chấm'}
                </button>
              </div>
            </div>
          )}
          {busy && (
            <div className="p-4 rounded-2xl bg-[#FFFCFA] border border-[#F3E3E3] space-y-2" role="status">
              <p className="text-sm font-semibold text-[#45303F] tabular-nums">Đã chạy {elapsed} giây (thường mất 1 đến 3 phút)</p>
              <ol className="list-decimal list-inside text-sm text-[#75606F] space-y-0.5">
                {PANEL_STEPS.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}

      {error && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-sm text-rose-800 space-y-1">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /> <span>{error}</span>
          </div>
          {failed && <p className="text-[#75606F]">Bài làm đã được lưu. Bấm "Chạy hội đồng chấm" để thử lại.</p>}
        </div>
      )}

      {outcome && result && <PanelResultView key={outcome.run.run_id} run={outcome.run} result={result} events={events} />}
      {!outcome && failed && events.length > 0 && <PanelTraceFallback events={events} />}

      <details className="group rounded-2xl border border-[#F3E3E3] bg-white">
        <summary className="cursor-pointer list-none px-4 py-3 text-sm font-semibold text-[#45303F] flex items-center justify-between gap-2">
          Xem ví dụ minh hoạ (dữ liệu mẫu, không phải bài chấm thật)
          <ChevronDown className="w-4 h-4 text-[#75606F] transition-transform group-open:rotate-180" aria-hidden="true" />
        </summary>
        <UC07StaticExamples />
      </details>
    </div>
  );
};

const PanelTraceFallback: React.FC<{ events: TraceEvent[] }> = ({ events }) => (
  <p className="text-xs text-[#75606F]">Đã ghi lại {events.length} bước xử lý của lượt chấm bị lỗi.</p>
);
