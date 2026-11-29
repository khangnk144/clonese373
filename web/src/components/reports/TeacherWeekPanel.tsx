import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Send } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { reportsApi } from '../../services/reports-api';
import type { TeacherWeekView } from '../../types/reports';
import { BandChip, Disclaimer, ErrorNote } from './BandChip';
import { ReportView } from './ReportView';
import { currentWeekStart, formatTime, REASON_LABELS, SKILL_NAMES, STATUS_LABELS } from './report-labels';

interface Props {
  learnerId: string;
  /** Called after anything changes the pending counts or report statuses. */
  onChanged: () => void;
  refreshKey: number;
}

/** One learner's weekly report for the teacher: records, the workflow status and Publish. */
export const TeacherWeekPanel: React.FC<Props> = ({ learnerId, onChanged, refreshKey }) => {
  const [week, setWeek] = useState(currentWeekStart());
  const [view, setView] = useState<TeacherWeekView | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setView(await reportsApi.learnerWeek(learnerId, week));
    } catch (err) {
      setView(null);
      setError(err instanceof ApiError ? err.detail : 'Không tải được báo cáo.');
    }
  }, [learnerId, week]);

  useEffect(() => {
    setNotice(null);
    void load();
  }, [load, refreshKey]);

  const run = async (work: () => Promise<string | null>) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      setNotice(await work());
      await load();
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Thao tác thất bại.');
    } finally {
      setBusy(false);
    }
  };

  const stored = view?.report ?? null;
  const pendingNow = view ? view.records.filter((r) => r.review_status === 'pending').length : 0;
  const canPublish = stored?.status === 'ready' && pendingNow === 0;
  const publishHint =
    pendingNow > 0 || stored?.status === 'awaiting_review'
      ? 'Còn điểm đang chờ duyệt: duyệt xong mới xuất bản được.'
      : stored?.status === 'published'
        ? 'Báo cáo đã được xuất bản cho học viên.'
        : !stored
          ? 'Hãy tạo báo cáo trước.'
          : null;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-xs font-bold text-[#5B2B3F]">
          Tuần (chọn một ngày trong tuần)
          <input type="date" value={week} onChange={(e) => e.target.value && setWeek(e.target.value)}
            className="mt-1 block rounded-lg border border-[#FFCCD9] px-2 py-1 text-sm font-normal" />
        </label>
        <button type="button" disabled={busy}
          onClick={() => run(async () => {
            const result = await reportsApi.startReport(learnerId, week);
            return result.created ? 'Đã chạy workflow báo cáo.' : 'Báo cáo đã có; đã tiếp tục nếu đang chờ duyệt.';
          })}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#FF6FA5] px-3 py-2 text-xs font-bold text-white disabled:opacity-50">
          {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
          {stored ? 'Tiếp tục / làm mới trạng thái' : 'Tạo báo cáo tuần'}
        </button>
        <button type="button" disabled={busy || !canPublish} title={publishHint ?? undefined}
          onClick={() => stored && run(async () => {
            await reportsApi.publish(stored.report_id);
            return 'Đã xuất bản báo cáo cho học viên.';
          })}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#1E9E78] px-3 py-2 text-xs font-bold text-white disabled:cursor-not-allowed disabled:opacity-40">
          <Send className="h-3.5 w-3.5" aria-hidden="true" /> Xuất bản cho học viên
        </button>
      </div>
      {publishHint && <p className="text-[11px] text-[#8B6275]">{publishHint}</p>}
      <ErrorNote message={error} />
      {notice && <p role="status" className="rounded-xl bg-[#E8F7EF] px-3 py-2 text-xs text-[#1B6B44]">{notice}</p>}

      {view && (
        <>
          <p className="text-sm font-bold text-[#5B2B3F]">
            {view.learner.display_name} · trạng thái:{' '}
            {stored ? STATUS_LABELS[stored.status] : 'chưa tạo báo cáo'}
          </p>
          <Disclaimer text={view.estimate_disclaimer} />
          <section className="space-y-2 rounded-2xl border border-[#FFE0EC] bg-white p-4">
            <h4 className="text-sm font-extrabold text-[#5B2B3F]">Điểm trong tuần (góc nhìn giáo viên)</h4>
            {view.records.length === 0 ? (
              <p className="text-xs text-[#8B6275]">Học viên chưa có bài chấm nào trong tuần này.</p>
            ) : (
              <ul className="divide-y divide-[#FFE0EC] text-sm">
                {view.records.map((r) => (
                  <li key={r.record_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-[#5B2B3F]">
                    <span>
                      <b>{SKILL_NAMES[r.skill]}</b> · AI {r.ai_band.toFixed(1)} · {formatTime(r.created_at)}
                      {r.review_reason && <span className="ml-2 text-[11px] text-[#8A5A00]">({REASON_LABELS[r.review_reason]})</span>}
                    </span>
                    <BandChip band={r.visible_band} source={r.band_source} />
                  </li>
                ))}
              </ul>
            )}
          </section>
          {stored?.report ? (
            <ReportView report={stored.report} />
          ) : (
            <p className="text-xs text-[#8B6275]">
              {stored?.status === 'awaiting_review'
                ? 'Báo cáo đang chờ giáo viên duyệt các điểm ở tab "Duyệt điểm"; sau khi duyệt xong workflow tự chạy tiếp.'
                : 'Chưa có báo cáo cho tuần này.'}
            </p>
          )}
        </>
      )}
    </div>
  );
};
