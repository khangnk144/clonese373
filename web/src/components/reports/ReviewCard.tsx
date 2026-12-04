import React, { useState } from 'react';
import { Check, Edit3, XCircle } from 'lucide-react';
import type { ReviewDecision, TeacherRecord } from '../../types/reports';
import { PanelRunViewer } from '../panel/PanelRunViewer';
import { BandChip, ErrorNote } from './BandChip';
import { formatBand, formatTime, SKILL_NAMES } from './report-labels';

const BAND_OPTIONS = Array.from({ length: 19 }, (_, i) => i * 0.5);
const CRITERIA_NAMES: Record<string, string> = {
  task_response: 'Task Response',
  task_achievement: 'Task Achievement',
  coherence_cohesion: 'Coherence & Cohesion',
  lexical_resource: 'Lexical Resource',
  grammatical_range_accuracy: 'Grammar',
  fluency_coherence: 'Fluency & Coherence',
  pronunciation: 'Pronunciation',
};

/** UC-09 Writing records keep per-task bands as criteria: task1, task1_words, task2, task2_words. */
function mockWritingTasks(record: TeacherRecord) {
  const c = record.criteria;
  if (record.uc !== 'uc09' || record.skill !== 'writing' || !c || !('task1' in c)) return null;
  return [1, 2]
    .filter((n) => `task${n}` in c)
    .map((n) => ({ task: n, band: c[`task${n}`], words: c[`task${n}_words`] ?? null }));
}

interface Pending {
  decision: ReviewDecision;
  band?: number;
  note: string;
}

interface Props {
  record: TeacherRecord;
  busy: boolean;
  onDecide: (record: TeacherRecord, input: { decision: ReviewDecision; teacher_band?: number; note?: string }) => Promise<string | null>;
}

/** One pending score: AI band and its context on the left, Duyệt / Sửa điểm / Từ chối on the right. */
export const ReviewCard: React.FC<Props> = ({ record, busy, onDecide }) => {
  const [mode, setMode] = useState<'adjust' | 'reject' | null>(null);
  const [band, setBand] = useState<number>(record.ai_band);
  const [note, setNote] = useState('');
  const [confirm, setConfirm] = useState<Pending | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showPanel, setShowPanel] = useState(false);

  const examTasks = mockWritingTasks(record);
  const needsNote = confirm?.decision !== 'approve';
  const ask = (decision: ReviewDecision) => {
    setError(null);
    if (decision !== 'approve' && note.trim().length < 3) {
      setError(decision === 'adjust' ? 'Nhập ghi chú lý do sửa điểm.' : 'Nhập lý do từ chối.');
      return;
    }
    setConfirm({ decision, band: decision === 'adjust' ? band : undefined, note: note.trim() });
  };

  const submit = async () => {
    if (!confirm) return;
    const failure = await onDecide(record, {
      decision: confirm.decision,
      teacher_band: confirm.band,
      note: confirm.note || undefined,
    });
    setConfirm(null);
    if (failure) setError(failure);
  };

  const describe = (p: Pending) =>
    p.decision === 'approve'
      ? `Duyệt điểm AI ${formatBand(record.ai_band)} cho ${record.learner_name ?? record.learner_id}?`
      : p.decision === 'adjust'
        ? `Sửa điểm ${formatBand(record.ai_band)} thành ${formatBand(p.band)} cho ${record.learner_name ?? record.learner_id}?`
        : `Từ chối điểm AI ${formatBand(record.ai_band)} của ${record.learner_name ?? record.learner_id}? Học viên sẽ không thấy band này.`;

  return (
    <li className="space-y-3 rounded-2xl border border-[#FFE0EC] bg-white p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="text-sm font-extrabold text-[#5B2B3F]">
            {record.learner_name ?? record.learner_id} · {SKILL_NAMES[record.skill]}
            {record.task ? ` · ${record.task}` : ''}
          </p>
          <p className="text-[11px] text-[#8B6275]">
            {formatTime(record.created_at)} · mã bài {record.attempt_ref} · {record.uc.toUpperCase()}
          </p>
          <p className="rounded-lg bg-[#FFF4DD] px-2 py-1 text-xs font-bold text-[#8A5A00]">
            Lý do cần duyệt: {record.reason_label ?? 'không rõ'}
          </p>
        </div>
        <div className="text-right text-xs text-[#5B2B3F]">
          <BandChip band={record.ai_band} source="ai_estimate" />
          <p className="mt-1">Lần trước: {formatBand(record.previous_visible_band)}</p>
          <p>Độ tin cậy: {record.confidence ?? 'không rõ'}</p>
        </div>
      </div>
      {record.flags.length > 0 && <p className="text-xs text-[#A12B3F]">Cờ: {record.flags.join(', ')}</p>}
      {examTasks ? (
        <div className="rounded-lg bg-[#FFF5F9] px-3 py-2 text-sm text-[#5B2B3F]">
          <p className="font-bold">
            {examTasks.map((t) => `Task ${t.task}: ${formatBand(t.band)}${t.words === 0 ? ' (bỏ trống)' : t.words === null ? '' : ` (${t.words} từ)`}`).join(' · ')}
          </p>
          <p className="text-[11px] text-[#8B6275]">
            Điểm phần Writing = (Task 1 + 2 × Task 2) / 3, làm tròn 0.5. Task bỏ trống tính 0 điểm.
          </p>
        </div>
      ) : record.criteria && (
        <table className="w-full text-xs text-[#5B2B3F]">
          <tbody>
            {Object.entries(record.criteria).map(([name, value]) => (
              <tr key={name} className="border-t border-[#FFE0EC]">
                <td className="py-1">{CRITERIA_NAMES[name] ?? name}</td>
                <td className="py-1 text-right font-mono">{value === null ? 'chưa chấm' : formatBand(value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {record.uc === 'uc07' && (
        <div className="space-y-2">
          <button type="button" aria-expanded={showPanel} onClick={() => setShowPanel((v) => !v)}
            className="cursor-pointer rounded-xl border border-[#FFCCD9] px-3 py-1.5 text-xs font-bold text-[#E04A86] hover:bg-[#FFF0F6]">
            {showPanel ? 'Ẩn bản chấm của hội đồng' : 'Xem bản chấm của hội đồng'}
          </button>
          {showPanel && <PanelRunViewer runId={record.attempt_ref} />}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => ask('approve')}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#1E9E78] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50">
          <Check className="h-3.5 w-3.5" aria-hidden="true" /> Duyệt
        </button>
        <button type="button" disabled={busy} onClick={() => setMode(mode === 'adjust' ? null : 'adjust')}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#B8791B] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50">
          <Edit3 className="h-3.5 w-3.5" aria-hidden="true" /> Sửa điểm
        </button>
        <button type="button" disabled={busy} onClick={() => setMode(mode === 'reject' ? null : 'reject')}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#C23A55] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50">
          <XCircle className="h-3.5 w-3.5" aria-hidden="true" /> Từ chối
        </button>
      </div>

      {mode && (
        <div className="space-y-2 rounded-xl bg-[#FFF5F9] p-3">
          {mode === 'adjust' && (
            <label className="flex items-center gap-2 text-xs font-bold text-[#5B2B3F]">
              Band mới
              <select value={band} onChange={(e) => setBand(Number(e.target.value))}
                className="rounded-lg border border-[#FFCCD9] bg-white px-2 py-1 font-mono">
                {BAND_OPTIONS.map((b) => (
                  <option key={b} value={b}>{b.toFixed(1)}</option>
                ))}
              </select>
            </label>
          )}
          <label className="block text-xs font-bold text-[#5B2B3F]">
            {mode === 'adjust' ? 'Ghi chú lý do sửa điểm (bắt buộc)' : 'Lý do từ chối (bắt buộc)'}
            <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} maxLength={1000}
              className="mt-1 w-full rounded-lg border border-[#FFCCD9] bg-white p-2 text-sm font-normal" />
          </label>
          <button type="button" disabled={busy} onClick={() => ask(mode)}
            className="cursor-pointer rounded-xl bg-[#FF6FA5] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50">
            {mode === 'adjust' ? 'Lưu điểm sửa' : 'Lưu từ chối'}
          </button>
        </div>
      )}
      <ErrorNote message={error} />

      {confirm && (
        <div role="dialog" aria-modal="true" aria-label="Xác nhận quyết định"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-sm space-y-3 rounded-2xl bg-white p-5 shadow-xl">
            <p className="text-sm font-bold text-[#5B2B3F]">{describe(confirm)}</p>
            {needsNote && confirm.note && <p className="rounded-lg bg-[#FFF5F9] p-2 text-xs text-[#5B2B3F]">Ghi chú: {confirm.note}</p>}
            <p className="text-[11px] text-[#8B6275]">Quyết định được ghi vào nhật ký (giá trị cũ và mới) và không hoàn tác được.</p>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setConfirm(null)}
                className="cursor-pointer rounded-xl border border-[#FFCCD9] px-3 py-1.5 text-xs font-bold text-[#5B2B3F]">Hủy</button>
              <button type="button" disabled={busy} onClick={submit}
                className="cursor-pointer rounded-xl bg-[#FF6FA5] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50">Xác nhận</button>
            </div>
          </div>
        </div>
      )}
    </li>
  );
};
