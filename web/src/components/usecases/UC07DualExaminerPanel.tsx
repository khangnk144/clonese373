import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, Loader2, Scale, Sparkles } from 'lucide-react';
import type { TraceEvent } from '../../types';
import type { PanelRun, PanelRunResult, WritingItemView } from '../../types/usecases';
import { api, ApiError } from '../../services/api-client';
import { failedRun, panelApi } from '../../services/panel-api';
import { previewWordCount } from '../../services/writingLabels';
import { WritingItemPicker, type PickerFilters } from '../writing/WritingItemPicker';
import { WritingPromptCard } from '../writing/WritingPromptCard';
import { PanelResultView } from '../panel/PanelResultView';
import { UC07StaticExamples } from './UC07StaticExamples';

const errorText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : 'Có lỗi không xác định. Hãy thử lại.';

const STEPS = [
  'Code kiểm tra một lần: đếm từ, đạo văn, lạc đề, câu hướng tới người chấm',
  'Giám khảo A và B chấm độc lập (mỗi bên prompt, model riêng; không thấy kết quả của nhau)',
  'Code đo độ lệch và quyết định có gọi moderator không',
  'Moderator (nếu vượt ngưỡng) chốt điểm hoặc chuyển giáo viên',
];

/** UC-07: Writing graded by two independent examiners and, past the threshold, a moderator. */
export const UC07DualExaminerPanel: React.FC = () => {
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
    api
      .writingBank()
      .then((rows) => {
        setItems(rows);
        setSelectedId((cur) => cur ?? rows.find((r) => r.task_type === 'task2')?.item_id ?? rows[0]?.item_id ?? null);
      })
      .catch((e) => setLoadError(errorText(e)));
  }, []);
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
    clearResult();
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
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      <div className="bg-gradient-to-r from-[#FFF0F6] via-white to-[#FFF5F9] border border-[#FFE0EC] rounded-3xl p-6 shadow-sm space-y-1">
        <h1 className="text-xl sm:text-2xl font-extrabold text-[#5B2B3F] flex items-center gap-2">
          <Scale className="w-6 h-6 text-[#E04A86]" /> Hội đồng chấm hai giám khảo và moderator
        </h1>
        <p className="text-xs sm:text-sm text-[#8B6275]">
          Hai giám khảo agent chấm độc lập cùng một bài Writing. Khi điểm tổng lệch quá 0,5 hoặc một tiêu chí lệch từ 1,0,
          moderator xem cả hai bản chấm và chốt điểm kèm lý do; nếu vẫn thiếu cơ sở, bài được chuyển giáo viên. Điểm ước
          lượng do AI chấm, chỉ dùng để luyện tập, không thay thế điểm thi chính thức.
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
          {outcome ? (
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
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="panel-essay" className="text-xs font-bold text-[#5B2B3F]">
                  Bài làm (viết hoặc dán vào):
                </label>
                <span
                  className={`text-sm font-mono font-extrabold ${words < item.min_words ? 'text-rose-600' : 'text-emerald-700'}`}
                >
                  {words} / {item.min_words} từ (đếm tạm)
                </span>
              </div>
              <textarea
                id="panel-essay"
                value={essay}
                onChange={(e) => setEssay(e.target.value)}
                disabled={busy}
                rows={14}
                placeholder="Nhập hoặc dán bài viết tại đây..."
                className="w-full p-4 rounded-2xl border border-[#FFE0EC] bg-[#FFFDFE] focus:outline-none focus:border-[#FF6FA5] focus:ring-2 focus:ring-[#FFCCE1] text-sm text-[#5B2B3F] leading-relaxed disabled:opacity-70"
              />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => void submit()}
                  disabled={busy || !essay.trim()}
                  className="px-8 py-3 rounded-2xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-60 disabled:cursor-not-allowed text-white font-extrabold text-sm shadow-md flex items-center gap-2"
                >
                  {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                  {busy ? 'Hội đồng đang chấm...' : 'Chạy hội đồng chấm'}
                </button>
              </div>
            </div>
          )}
          {busy && (
            <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-2" role="status">
              <p className="text-xs font-bold text-[#5B2B3F]">Đã chạy {elapsed} giây (thường mất 1 đến 3 phút)</p>
              <ol className="list-decimal list-inside text-xs text-[#8B6275] space-y-0.5">
                {STEPS.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}

      {error && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-800 space-y-1">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" /> <span>{error}</span>
          </div>
          {failed && <p className="text-[#8B6275]">Bài làm đã được lưu (mã lượt chấm {failed.run_id.slice(0, 8)}). Bấm chạy lại để chấm lại.</p>}
        </div>
      )}

      {outcome && result && <PanelResultView key={outcome.run.run_id} run={outcome.run} result={result} events={events} />}
      {!outcome && failed && events.length > 0 && <PanelTraceFallback events={events} />}

      <details className="rounded-2xl border border-dashed border-[#FFCCD9] bg-white/60">
        <summary className="cursor-pointer px-4 py-3 text-xs font-bold text-[#8B6275]">
          Ví dụ minh hoạ (dữ liệu tĩnh), không phải kết quả của agent
        </summary>
        <UC07StaticExamples />
      </details>
    </div>
  );
};

const PanelTraceFallback: React.FC<{ events: TraceEvent[] }> = ({ events }) => (
  <p className="text-[11px] text-[#8B6275]">Đã ghi {events.length} sự kiện coordination trace cho lượt chấm lỗi.</p>
);
