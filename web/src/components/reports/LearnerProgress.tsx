import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Trash2 } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { authApi } from '../../services/auth-api';
import type { MyRecord } from '../../services/auth-api';
import { reportsApi } from '../../services/reports-api';
import type { ReportSummary, StoredReport } from '../../types/reports';
import { AssistantBox } from './AssistantBox';
import { BandChip, Disclaimer, ErrorNote } from './BandChip';
import { ReportView } from './ReportView';
import { formatDate, formatTime, SKILL_NAMES } from './report-labels';

const CONFIRM_PHRASE = 'XOA DU LIEU';

/** Learner screen of UC-10 ("Tiến bộ của tôi"): published weekly reports, own live scores, own data. */
export const LearnerProgress: React.FC = () => {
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
      <div role="status" className="flex items-center gap-2 p-8 text-sm text-[#8B6275]">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Đang tải…
      </div>
    );
  }

  const sorted = [...records].sort((a, b) => b.created_at - a.created_at);
  return (
    <div className="mx-auto max-w-4xl space-y-5 p-4 md:p-6">
      <header className="space-y-1">
        <h2 className="text-xl font-extrabold text-[#5B2B3F]">Tiến bộ của tôi</h2>
        <p className="text-xs text-[#8B6275]">Báo cáo tuần chỉ hiện sau khi giáo viên đã duyệt và xuất bản.</p>
        <Disclaimer text={disclaimer} />
      </header>
      <ErrorNote message={error} />
      {deleted && <p role="status" className="rounded-xl bg-[#E8F7EF] px-3 py-2 text-xs text-[#1B6B44]">{deleted}</p>}

      <section className="space-y-2">
        <h3 className="text-sm font-extrabold text-[#5B2B3F]">Báo cáo tuần đã xuất bản</h3>
        {reports.length === 0 ? (
          <p className="rounded-2xl border border-[#FFE0EC] bg-white p-4 text-sm text-[#8B6275]">
            Chưa có báo cáo nào được giáo viên xuất bản cho bạn.
          </p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {reports.map((r) => (
              <li key={r.report_id}>
                <button type="button" onClick={() => open(r.report_id)}
                  className={`cursor-pointer rounded-xl border px-3 py-2 text-xs font-bold ${detail?.report_id === r.report_id ? 'border-[#FF6FA5] bg-[#FFF0F6]' : 'border-[#FFCCD9] bg-white'} text-[#5B2B3F]`}>
                  Tuần {formatDate(r.week_start)}
                  {r.overall !== null && <span className="ml-2 font-mono">{r.overall.toFixed(1)}</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
        {detail?.report && <ReportView report={detail.report} />}
      </section>

      <section className="space-y-2">
        <h3 className="text-sm font-extrabold text-[#5B2B3F]">Điểm của tôi</h3>
        {sorted.length === 0 ? (
          <p className="text-sm text-[#8B6275]">Chưa có bài nào được chấm.</p>
        ) : (
          <ul className="divide-y divide-[#FFE0EC] rounded-2xl border border-[#FFE0EC] bg-white px-4">
            {sorted.map((r) => (
              <li key={r.record_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm text-[#5B2B3F]">
                <span>
                  <b>{SKILL_NAMES[r.skill]}</b>
                  {r.task ? ` · ${r.task}` : ''}{' '}
                  <span className="text-[11px] text-[#8B6275]">{formatTime(r.created_at)}</span>
                </span>
                <span className="flex flex-col items-end gap-1">
                  <BandChip band={r.visible_band} source={r.band_source} />
                  {r.review_status === 'pending' && (
                    <span className="text-[11px] text-[#6B5A75]">Điểm sẽ hiện sau khi giáo viên duyệt.</span>
                  )}
                  {r.teacher_note && <span className="max-w-xs text-right text-[11px] text-[#8B6275]">GV: {r.teacher_note}</span>}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <AssistantBox ask={reportsApi.askMe}
        hint="Trợ lý chỉ trả lời về dữ liệu của chính bạn. Hỏi về học viên khác sẽ bị từ chối." />

      <section className="space-y-2 rounded-2xl border border-[#F5BFC8] bg-[#FFF5F7] p-4">
        <h3 className="text-sm font-extrabold text-[#A12B3F]">Xoá dữ liệu của tôi</h3>
        <p className="text-xs text-[#5B2B3F]">
          Xoá điểm, báo cáo, thẻ từ vựng, bài làm và lịch sử của tài khoản này. Không thể hoàn tác. Gõ{' '}
          <b className="font-mono">{CONFIRM_PHRASE}</b> để xác nhận.
        </p>
        <div className="flex flex-wrap gap-2">
          <input value={typed} onChange={(e) => setTyped(e.target.value)} aria-label="Gõ cụm xác nhận xoá dữ liệu"
            className="rounded-lg border border-[#F5BFC8] px-2 py-1 font-mono text-sm" />
          <button type="button" disabled={typed.trim() !== CONFIRM_PHRASE || deleting} onClick={wipe}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#C23A55] px-3 py-1.5 text-xs font-bold text-white disabled:cursor-not-allowed disabled:opacity-40">
            {deleting ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
            Xoá dữ liệu của tôi
          </button>
        </div>
      </section>
    </div>
  );
};
