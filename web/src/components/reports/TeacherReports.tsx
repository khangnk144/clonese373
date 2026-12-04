import React, { useCallback, useEffect, useState } from 'react';
import { ClipboardCheck, FileBarChart, History, Loader2, MessageSquare } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { reportsApi } from '../../services/reports-api';
import type { ClassOverview, ReviewDecision, ReviewQueue, TeacherRecord, AuditEntryView } from '../../types/reports';
import { AssistantBox } from './AssistantBox';
import { AuditTable } from './AuditTable';
import { Disclaimer, ErrorNote } from './BandChip';
import { PippiMascot } from '../PippiMascot';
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
          (resumed ? ` Báo cáo được cập nhật: ${resumed}.` : '') +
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
      <div role="status" className="flex items-center gap-2 p-8 text-sm text-[#75606F]">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Đang tải lớp của bạn…
      </div>
    );
  }

  const current = classes.find((c) => c.class_id === classId) ?? classes[0];
  const reviews = (queue?.reviews ?? []).filter((r) => !current || r.class_id === current.class_id);

  return (
    <div className="mx-auto max-w-5xl space-y-5 px-4 py-8 sm:px-6">
      <header className="space-y-1.5">
        <h1 className="font-display text-2xl font-bold text-[#45303F]">Báo cáo và duyệt điểm</h1>
        <p className="text-sm text-[#75606F]">
          Bạn chỉ thấy và duyệt điểm của học viên trong lớp mình dạy. Mọi lần xem, duyệt, sửa điểm đều được ghi nhật ký.
        </p>
        <Disclaimer text={queue?.estimate_disclaimer} />
      </header>

      {classes.length > 1 && (
        <label className="text-sm font-semibold text-[#45303F]">
          Lớp{' '}
          <select value={current?.class_id} onChange={(e) => { setClassId(e.target.value); setLearnerId(null); }}
            className="rounded-xl border border-[#F3E3E3] bg-white px-2 py-1.5 font-normal">
            {classes.map((c) => (
              <option key={c.class_id} value={c.class_id}>{c.name} ({c.pending_count} chờ duyệt)</option>
            ))}
          </select>
        </label>
      )}
      {current && classes.length === 1 && <p className="text-sm font-semibold text-[#45303F]">Lớp {current.name}</p>}
      {!current && <p className="text-sm text-[#75606F]">Bạn chưa được phân công lớp nào.</p>}

      <nav className="flex gap-1 overflow-x-auto border-b border-[#F3E3E3]" aria-label="Chức năng báo cáo">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" onClick={() => setTab(id)} aria-current={tab === id ? 'page' : undefined}
            className={`-mb-px inline-flex shrink-0 cursor-pointer items-center gap-1.5 border-b-2 px-3 py-2.5 text-sm font-semibold ${tab === id ? 'border-[#C73C78] text-[#C73C78]' : 'border-transparent text-[#75606F] hover:text-[#45303F]'}`}>
            <Icon className="h-4 w-4" aria-hidden="true" />
            {label}
            {id === 'review' && current ? ` (${reviews.length})` : ''}
          </button>
        ))}
      </nav>

      <ErrorNote message={error} />
      {notice && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</p>}

      {tab === 'review' && (
        reviews.length === 0 ? (
          <div className="flex items-center gap-3 rounded-2xl border border-[#F3E3E3] bg-white p-5">
            <PippiMascot mood="celebrating" size={56} />
            <p className="text-sm text-[#75606F]">Không có điểm nào đang chờ duyệt. Lớp bạn đã được duyệt hết rồi.</p>
          </div>
        ) : (
          <ul className="space-y-3">
            {reviews.map((r) => (
              <ReviewCard key={r.record_id} record={r} busy={busy} onDecide={decide} />
            ))}
          </ul>
        )
      )}

      {tab === 'week' && current && (
        <div className="grid gap-4 md:grid-cols-[280px_1fr]">
          <ul className="space-y-1" aria-label="Học viên trong lớp">
            {current.learners.map((l) => (
              <li key={l.learner_id}>
                <button type="button" onClick={() => setLearnerId(l.learner_id)}
                  className={`flex w-full cursor-pointer items-center justify-between rounded-xl border px-3 py-2 text-left text-sm ${learnerId === l.learner_id ? 'border-[#C73C78] bg-[#FFF5F8]' : 'border-[#F3E3E3] bg-white hover:bg-[#FFF5F8]'}`}>
                  <span className="font-semibold text-[#45303F]">{l.display_name}</span>
                  {l.pending_count > 0 && (
                    <span className="shrink-0 whitespace-nowrap rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800">{l.pending_count} chờ duyệt</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
          {learnerId ? (
            <TeacherWeekPanel learnerId={learnerId} refreshKey={refreshKey} onChanged={() => void reload()} />
          ) : (
            <p className="text-sm text-[#75606F]">Chọn một học viên để xem hoặc tạo báo cáo tuần.</p>
          )}
        </div>
      )}

      {tab === 'audit' && <AuditTable entries={audit} />}

      {tab === 'assistant' && (
        <AssistantBox ask={reportsApi.askTeacher} placeholder="Ví dụ: Lớp tôi còn bao nhiêu điểm chờ duyệt?"
          hint="Trợ lý chỉ đọc số liệu tổng hợp của lớp bạn. Yêu cầu xem lớp khác sẽ bị từ chối và ghi nhật ký." />
      )}
    </div>
  );
};
