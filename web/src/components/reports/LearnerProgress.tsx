import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Trash2 } from 'lucide-react';
import { PippiMascot } from '../PippiMascot';
import { AccountSummaryCard } from '../AccountSummaryCard';
import { ApiError } from '../../services/api-client';
import { authApi } from '../../services/auth-api';
import type { MyRecord } from '../../services/auth-api';
import { reportsApi } from '../../services/reports-api';
import type { ReportSummary, StoredReport } from '../../types/reports';
import { AssistantBox } from './AssistantBox';
import { BandChip, Disclaimer, ErrorNote } from './BandChip';
import { ReportView } from './ReportView';
import { formatDate, formatTime, SKILL_NAMES, taskLabel } from './report-labels';

const CONFIRM_PHRASE = 'XOA DU LIEU';

/** Learner screen of UC-10 ("Tiến bộ của tôi"): published weekly reports, own live scores, own data. */
export const LearnerProgress: React.FC<{ onNavigateToPractice: () => void }> = ({ onNavigateToPractice }) => {
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [detail, setDetail] = useState<StoredReport | null>(null);
  const [records, setRecords] = useState<MyRecord[]>([]);
  const [disclaimer, setDisclaimer] = useState<string | undefined>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [typed, setTyped] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [deleted, setDeleted] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [r, mine] = await Promise.all([reportsApi.myReports(), authApi.myRecords()]);
      setReports(r.reports);
      setRecords(mine.records);
      setDisclaimer(mine.estimate_disclaimer);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không tải được dữ liệu tiến bộ.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const open = async (id: string) => {
    try {
      setDetail(await reportsApi.myReport(id));
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không mở được báo cáo.');
    }
  };

  const wipe = async () => {
    setDeleting(true);
    try {
      const result = await authApi.deleteMyData();
      const total = Object.values(result.deleted).reduce((a, b) => a + b, 0);
      setDeleted(`Đã xoá dữ liệu của bạn (${total} mục).`);
      setDetail(null);
      setTyped('');
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không xoá được dữ liệu.');
    } finally {
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div role="status" className="flex items-center gap-2 p-8 text-sm text-[#75606F]">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Đang tải…
      </div>
    );
  }

  const sorted = [...records].sort((a, b) => b.created_at - a.created_at);
  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6">
      <header className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_220px] sm:items-start">
        <div className="space-y-1.5">
          <h1 className="font-display text-2xl font-bold text-[#45303F]">Tiến bộ của tôi</h1>
          <p className="text-sm text-[#75606F]">Báo cáo tuần chỉ hiện sau khi giáo viên đã duyệt và xuất bản.</p>
          <Disclaimer text={disclaimer} />
        </div>
        <AccountSummaryCard
          description="Hệ thống và củng cố từ vựng đã học"
          actionLabel="Ôn tập"
          onActionClick={onNavigateToPractice}
        />
      </header>
      <ErrorNote message={error} />
      {deleted && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{deleted}</p>}

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_minmax(0,1fr)]">
        <section aria-labelledby="learner-scores-title" className="min-w-0 space-y-3 rounded-2xl border border-[#F3E3E3] bg-white p-5">
          <h2 id="learner-scores-title" className="font-display text-lg font-semibold text-[#45303F]">Điểm của tôi</h2>
          {sorted.length === 0 ? (
            <p className="text-sm text-[#75606F]">Chưa có bài nào được chấm.</p>
          ) : (
            <ul className="divide-y divide-[#F3E3E3]">
              {sorted.map((r) => (
                <li key={r.record_id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm text-[#45303F]">
                  <span>
                    <span className="font-semibold">{SKILL_NAMES[r.skill]}</span>
                    {r.task ? ` · ${taskLabel(r.task)}` : ''}
                    <span className="block text-xs text-[#75606F]">{formatTime(r.created_at)}</span>
                  </span>
                  <span className="flex flex-col items-end gap-1">
                    <BandChip band={r.visible_band} source={r.band_source} />
                    {r.review_status === 'pending' && (
                      <span className="text-xs text-[#75606F]">Điểm sẽ hiện sau khi giáo viên duyệt.</span>
                    )}
                    {r.teacher_note && <span className="max-w-xs text-right text-xs text-[#75606F]">Giáo viên: {r.teacher_note}</span>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <AssistantBox
          ask={reportsApi.askMe}
          placeholder="Ví dụ: Tuần này điểm Writing của tôi thế nào?"
          suggestions={[
            'Tóm tắt điểm của tôi tuần này',
            'Kỹ năng nào nên ưu tiên luyện?',
            'Gợi ý mục tiêu học tập tuần tới',
          ]}
        />

        <section aria-labelledby="learner-progress-title" className="min-w-0 space-y-3 rounded-2xl border border-[#F3E3E3] bg-white p-5">
          <h2 id="learner-progress-title" className="font-display text-lg font-semibold text-[#45303F]">Báo cáo tiến độ</h2>
          {reports.length === 0 ? (
            <div className="flex items-center gap-3">
              <PippiMascot mood="thinking" size={56} />
              <p className="text-sm text-[#75606F]">
                Chưa có báo cáo tuần nào. Khi giáo viên duyệt điểm và xuất bản, báo cáo sẽ hiện ở đây.
              </p>
            </div>
          ) : (
            <>
              <ul className="flex flex-wrap gap-2">
                {reports.map((r) => (
                  <li key={r.report_id}>
                    <button type="button" onClick={() => open(r.report_id)}
                      className={`cursor-pointer rounded-xl border px-3 py-2 text-sm font-semibold ${detail?.report_id === r.report_id ? 'border-[#C73C78] bg-[#FFF5F8]' : 'border-[#F3E3E3] bg-white hover:bg-[#FFF5F8]'} text-[#45303F]`}>
                      Tuần {formatDate(r.week_start)}
                      {r.overall !== null && <span className="ml-2 tabular-nums">{r.overall.toFixed(1)}</span>}
                    </button>
                  </li>
                ))}
              </ul>
              {detail?.report && <ReportView report={detail.report} />}
            </>
          )}
        </section>
      </div>

      <section className="space-y-2 rounded-2xl border border-[#F3E3E3] bg-white p-5">
        <h2 className="font-display text-lg font-semibold text-[#45303F]">Xoá dữ liệu của tôi</h2>
        <p className="text-sm text-[#75606F]">
          Xoá điểm, báo cáo, thẻ từ vựng, bài làm và lịch sử của tài khoản này. Không thể hoàn tác. Gõ{' '}
          <b className="text-[#45303F]">{CONFIRM_PHRASE}</b> để xác nhận.
        </p>
        <div className="flex flex-wrap gap-2">
          <input value={typed} onChange={(e) => setTyped(e.target.value)} aria-label="Gõ cụm xác nhận xoá dữ liệu"
            className="rounded-xl border border-[#F3E3E3] px-3 py-1.5 text-sm" />
          <button type="button" disabled={typed.trim() !== CONFIRM_PHRASE || deleting} onClick={wipe}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-4 py-2 text-sm font-semibold text-rose-700 hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-40">
            {deleting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Trash2 className="h-4 w-4" aria-hidden="true" />}
            Xoá dữ liệu của tôi
          </button>
        </div>
      </section>
    </div>
  );
};
