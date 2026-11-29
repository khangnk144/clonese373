import React, { useCallback, useEffect, useState } from 'react';
import { ClipboardCheck, FileBarChart, History, Loader2, MessageSquare } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { reportsApi } from '../../services/reports-api';
import type { ClassOverview, ReviewDecision, ReviewQueue, TeacherRecord, AuditEntryView } from '../../types/reports';
import { AssistantBox } from './AssistantBox';
import { AuditTable } from './AuditTable';
import { Disclaimer, ErrorNote } from './BandChip';
import { ReviewCard } from './ReviewCard';
import { TeacherWeekPanel } from './TeacherWeekPanel';

type Tab = 'review' | 'week' | 'audit' | 'assistant';
const TABS: { id: Tab; label: string; icon: React.ElementType }[] = [
  { id: 'review', label: 'Duyệt điểm', icon: ClipboardCheck },
  { id: 'week', label: 'Báo cáo tuần', icon: FileBarChart },
  { id: 'audit', label: 'Nhật ký truy cập', icon: History },
  { id: 'assistant', label: 'Trợ lý', icon: MessageSquare },
];

/** Teacher screen of UC-10: review queue, weekly reports of own classes, audit log, assistant. */
export const TeacherReports: React.FC = () => {
  const [tab, setTab] = useState<Tab>('review');
  const [classes, setClasses] = useState<ClassOverview[]>([]);
  const [queue, setQueue] = useState<ReviewQueue | null>(null);
  const [audit, setAudit] = useState<AuditEntryView[]>([]);
  const [classId, setClassId] = useState<string | null>(null);
  const [learnerId, setLearnerId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const reload = useCallback(async () => {
    try {
      const [c, q] = await Promise.all([reportsApi.teacherClasses(), reportsApi.teacherReviews()]);
      setClasses(c.classes);
      setQueue(q);
      setClassId((cur) => cur ?? c.classes[0]?.class_id ?? null);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không tải được dữ liệu lớp.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  useEffect(() => {
    if (tab !== 'audit') return;
    reportsApi.audit(100).then((r) => setAudit(r.entries)).catch((err) =>
      setError(err instanceof ApiError ? err.detail : 'Không tải được nhật ký.'));
  }, [tab, refreshKey]);

  const decide = async (
    record: TeacherRecord,
    input: { decision: ReviewDecision; teacher_band?: number; note?: string }
  ): Promise<string | null> => {
    setBusy(true);
    setNotice(null);
    try {
      const result = await reportsApi.review(record.record_id, input);
      const resumed = result.reports_resumed.map((r) => r.status_label).join(', ');
      setNotice(
        `Đã lưu quyết định cho ${record.learner_name ?? record.learner_id}.` +
          (resumed ? ` Báo cáo tiếp tục: ${resumed}.` : '') +
          (result.warning ? ` ${result.warning}` : '')
      );
      setRefreshKey((k) => k + 1);
      await reload();
      return null;
    } catch (err) {
      await reload();
      return err instanceof ApiError ? err.detail : 'Không lưu được quyết định.';
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div role="status" className="flex items-center gap-2 p-8 text-sm text-[#8B6275]">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Đang tải lớp của bạn…
      </div>
    );
  }

  const current = classes.find((c) => c.class_id === classId) ?? classes[0];
  const reviews = (queue?.reviews ?? []).filter((r) => !current || r.class_id === current.class_id);

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4 md:p-6">
      <header className="space-y-1">
        <h2 className="text-xl font-extrabold text-[#5B2B3F]">Báo cáo tiến bộ và duyệt điểm</h2>
        <p className="text-xs text-[#8B6275]">
          Bạn chỉ thấy và duyệt điểm của học viên trong lớp mình dạy. Mọi lần xem, duyệt, sửa điểm đều được ghi nhật ký.
        </p>
        <Disclaimer text={queue?.estimate_disclaimer} />
      </header>

      {classes.length > 1 && (
        <label className="text-xs font-bold text-[#5B2B3F]">
          Lớp{' '}
          <select value={current?.class_id} onChange={(e) => { setClassId(e.target.value); setLearnerId(null); }}
            className="rounded-lg border border-[#FFCCD9] bg-white px-2 py-1">
            {classes.map((c) => (
              <option key={c.class_id} value={c.class_id}>{c.name} ({c.pending_count} chờ duyệt)</option>
            ))}
          </select>
        </label>
      )}
      {current && classes.length === 1 && <p className="text-sm font-bold text-[#5B2B3F]">{current.name}</p>}
      {!current && <p className="text-sm text-[#8B6275]">Bạn chưa được phân công lớp nào.</p>}

      <nav className="flex flex-wrap gap-2" aria-label="Chức năng báo cáo">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" onClick={() => setTab(id)} aria-current={tab === id ? 'page' : undefined}
            className={`inline-flex cursor-pointer items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold ${tab === id ? 'bg-[#FF6FA5] text-white' : 'bg-white text-[#5B2B3F] border border-[#FFCCD9]'}`}>
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            {label}
            {id === 'review' && current ? ` (${reviews.length})` : ''}
          </button>
        ))}
      </nav>

      <ErrorNote message={error} />
      {notice && <p role="status" className="rounded-xl bg-[#E8F7EF] px-3 py-2 text-xs text-[#1B6B44]">{notice}</p>}

      {tab === 'review' && (
        reviews.length === 0 ? (
          <p className="rounded-2xl border border-[#FFE0EC] bg-white p-4 text-sm text-[#8B6275]">Không có điểm nào đang chờ duyệt.</p>
        ) : (
          <ul className="space-y-3">
            {reviews.map((r) => (
              <ReviewCard key={r.record_id} record={r} busy={busy} onDecide={decide} />
            ))}
          </ul>
        )
      )}

      {tab === 'week' && current && (
        <div className="grid gap-4 md:grid-cols-[220px_1fr]">
          <ul className="space-y-1" aria-label="Học viên trong lớp">
            {current.learners.map((l) => (
              <li key={l.learner_id}>
                <button type="button" onClick={() => setLearnerId(l.learner_id)}
                  className={`flex w-full cursor-pointer items-center justify-between rounded-xl border px-3 py-2 text-left text-xs ${learnerId === l.learner_id ? 'border-[#FF6FA5] bg-[#FFF0F6]' : 'border-[#FFE0EC] bg-white'}`}>
                  <span className="font-bold text-[#5B2B3F]">{l.display_name}</span>
                  {l.pending_count > 0 && (
                    <span className="rounded-full bg-[#F3F0F5] px-2 py-0.5 font-bold text-[#6B5A75]">{l.pending_count} chờ duyệt</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
          {learnerId ? (
            <TeacherWeekPanel learnerId={learnerId} refreshKey={refreshKey} onChanged={() => void reload()} />
          ) : (
            <p className="text-sm text-[#8B6275]">Chọn một học viên để xem hoặc tạo báo cáo tuần.</p>
          )}
        </div>
      )}

      {tab === 'audit' && <AuditTable entries={audit} />}

      {tab === 'assistant' && (
        <AssistantBox ask={reportsApi.askTeacher}
          hint="Trợ lý chỉ đọc số liệu tổng hợp của lớp bạn. Yêu cầu xem lớp khác sẽ bị từ chối và ghi nhật ký." />
      )}
    </div>
  );
};
