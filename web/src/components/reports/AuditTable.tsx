import React from 'react';
import type { AuditEntryView } from '../../types/reports';
import { formatTime } from './report-labels';

const show = (value: unknown): string => {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'object') {
    const v = value as Record<string, unknown>;
    if ('visible_band' in v || 'review_status' in v) {
      const band = v.visible_band === null || v.visible_band === undefined ? 'ẩn' : String(v.visible_band);
      return `${String(v.review_status ?? '')} · band ${band}`;
    }
    return JSON.stringify(value);
  }
  return String(value);
};

/** Who did what to whom and when, with old and new values (acceptance criterion 5). */
export const AuditTable: React.FC<{ entries: AuditEntryView[] }> = ({ entries }) =>
  entries.length === 0 ? (
    <p className="text-xs text-[#8B6275]">Chưa có dòng nhật ký nào.</p>
  ) : (
    <div className="overflow-x-auto rounded-2xl border border-[#FFE0EC] bg-white">
      <table className="w-full text-left text-xs text-[#5B2B3F]">
        <thead className="bg-[#FFF5F9] text-[#8B6275]">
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
            <tr key={e.id} className="border-t border-[#FFE0EC] align-top">
              <td className="p-2 whitespace-nowrap">{formatTime(e.at)}</td>
              <td className="p-2">{e.actor_name ?? e.actor_id ?? '—'}</td>
              <td className="p-2 font-bold">{e.action_label}</td>
              <td className="p-2">{e.target_name ?? e.target_learner_id ?? '—'}</td>
              <td className="p-2 font-mono">{show(e.old_value)}</td>
              <td className="p-2 font-mono">{show(e.new_value)}</td>
              <td className={`p-2 font-bold ${e.outcome === 'denied' ? 'text-[#A12B3F]' : 'text-[#1B6B44]'}`}>
                {e.outcome === 'denied' ? `Từ chối${e.reason ? ` (${e.reason})` : ''}` : 'Cho phép'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
