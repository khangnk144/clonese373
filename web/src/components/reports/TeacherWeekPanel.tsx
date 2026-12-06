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
        <label className="text-sm font-semibold text-[#45303F]">
          Tuần (chọn một ngày trong tuần)
          <input type="date" value={week} onChange={(e) => e.target.value && setWeek(e.target.value)}
            className="mt-1 block rounded-xl border border-[#F3E3E3] px-2 py-1.5 text-sm font-normal" />
        </label>
        <button type="button" disabled={busy}
          onClick={() => run(async () => {
            const result = await reportsApi.startReport(learnerId, week);
            return result.created ? 'Đã tạo báo cáo tuần.' : 'Báo cáo tuần này đã có; đã cập nhật trạng thái.';
          })}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#C73C78] px-4 py-2 text-sm font-semibold text-white hover:bg-[#A8305F] disabled:opacity-50">
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          {stored ? 'Cập nhật báo cáo' : 'Tạo báo cáo tuần'}
        </button>
        <button type="button" disabled={busy || !canPublish} title={publishHint ?? undefined}
          onClick={() => stored && run(async () => {
            await reportsApi.publish(stored.report_id);
            return 'Đã xuất bản báo cáo cho học viên.';
          })}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-[#F3E3E3] bg-white px-4 py-2 text-sm font-semibold text-[#45303F] hover:bg-[#FFF5F8] disabled:cursor-not-allowed disabled:opacity-40">
          <Send className="h-4 w-4" aria-hidden="true" /> Xuất bản cho học viên
        </button>
      </div>
      {publishHint && <p className="text-xs text-[#75606F]">{publishHint}</p>}
      <ErrorNote message={error} />
      {notice && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p>}

      {view && (
        <>
          <p className="text-sm font-semibold text-[#45303F]">
            {view.learner.display_name} · trạng thái:{' '}
            {stored ? STATUS_LABELS[stored.status] : 'chưa tạo báo cáo'}
          </p>
          <Disclaimer text={view.estimate_disclaimer} />
          <section className="space-y-2 rounded-2xl border border-[#F3E3E3] bg-white p-5">
            <h4 className="text-base font-semibold text-[#45303F]">Điểm trong tuần (góc nhìn giáo viên)</h4>
            {view.records.length === 0 ? (
              <p className="text-sm text-[#75606F]">Học viên chưa có bài chấm nào trong tuần này.</p>
            ) : (
              <ul className="divide-y divide-[#F3E3E3] text-sm">
                {view.records.map((r) => (
                  <li key={r.record_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-[#45303F]">
                    <span>
                      <span className="font-semibold">{SKILL_NAMES[r.skill]}</span> · AI <span className="tabular-nums">{r.ai_band.toFixed(1)}</span> · {formatTime(r.created_at)}
                      {r.review_reason && <span className="ml-2 text-xs text-amber-800">({REASON_LABELS[r.review_reason]})</span>}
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
            <p className="text-sm text-[#75606F]">
              {stored?.status === 'awaiting_review'
                ? 'Báo cáo đang chờ giáo viên duyệt các điểm ở tab "Duyệt điểm"; duyệt xong thì báo cáo tự hoàn tất.'
                : 'Chưa có báo cáo cho tuần này.'}
            </p>
          )}
        </>
      )}
    </div>
  );
};
