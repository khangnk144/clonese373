import React from 'react';
import type { AuditEntryView } from '../../types/reports';
import { formatTime } from './report-labels';

const REVIEW_STATUS: Record<string, string> = {
  not_required: 'không cần duyệt',
  pending: 'chờ duyệt',
  approved: 'đã duyệt',
  adjusted: 'đã sửa',
  rejected: 'đã từ chối',
};
const VALUE_KEYS: Record<string, string> = { count: 'số bản ghi', pending: 'chờ duyệt' };

const show = (value: unknown): string => {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'object') {
    const v = value as Record<string, unknown>;
    if ('visible_band' in v || 'review_status' in v) {
      const band = v.visible_band === null || v.visible_band === undefined ? 'ẩn' : String(v.visible_band);
      const status = String(v.review_status ?? '');
      return `${REVIEW_STATUS[status] ?? status} · band ${band}`;
    }
    return Object.entries(v)
      .map(([k, x]) => `${VALUE_KEYS[k] ?? k}: ${typeof x === 'object' && x !== null ? JSON.stringify(x) : String(x)}`)
      .join(', ');
  }
  return String(value);
};

/** Who did what to whom and when, with old and new values (acceptance criterion 5). */
export const AuditTable: React.FC<{ entries: AuditEntryView[] }> = ({ entries }) =>
  entries.length === 0 ? (
    <p className="rounded-2xl border border-[#F3E3E3] bg-white p-5 text-sm text-[#75606F]">Chưa có dòng nhật ký nào.</p>
  ) : (
    <div className="overflow-x-auto rounded-2xl border border-[#F3E3E3] bg-white">
      <table className="w-full text-left text-sm text-[#45303F]">
        <thead className="bg-[#FFF5F8] text-xs text-[#75606F]">
          <tr>
            <th className="p-2">Thời điểm</th>
            <th className="p-2">Người thực hiện</th>
            <th className="p-2">Hành động</th>
            <th className="p-2">Học viên</th>
            <th className="p-2">Giá trị cũ</th>
            <th className="p-2">Giá trị mới</th>
            <th className="p-2">Kết quả</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((e) => (
            <tr key={e.id} className="border-t border-[#F3E3E3] align-top">
              <td className="p-2 whitespace-nowrap">{formatTime(e.at)}</td>
              <td className="p-2">{e.actor_name ?? e.actor_id ?? '—'}</td>
              <td className="p-2 font-semibold">{e.action_label}</td>
              <td className="p-2">{e.target_name ?? e.target_learner_id ?? '—'}</td>
              <td className="p-2">{show(e.old_value)}</td>
              <td className="p-2">{show(e.new_value)}</td>
              <td className={`p-2 font-semibold ${e.outcome === 'denied' ? 'text-rose-700' : 'text-emerald-800'}`}>
                {e.outcome === 'denied' ? `Từ chối${e.reason ? ` (${e.reason})` : ''}` : 'Cho phép'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
