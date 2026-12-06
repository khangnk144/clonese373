import React from 'react';
import { AlertTriangle } from 'lucide-react';
import type { PanelExaminerResult, PanelModeratorOutput } from '../../types/usecases';
import { CRITERION_NAMES } from '../../services/writingLabels';

interface Props {
  moderator: PanelModeratorOutput;
  examiners: PanelExaminerResult[];
  disclaimer: string;
}

/** Moderator decision: per-criterion final band next to the two examiners' bands, rationale, citations. */
export const PanelModeratorCard: React.FC<Props> = ({ moderator, examiners, disclaimer }) => {
  const [a, b] = examiners;
  return (
    <section className="p-4 sm:p-5 rounded-2xl border border-[#F3E3E3] bg-white space-y-4" aria-label="Moderator">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-display text-lg font-bold text-[#45303F]">Moderator</h3>
        <details className="text-xs text-[#75606F] text-right">
          <summary className="cursor-pointer">Chi tiết kỹ thuật</summary>
          <p className="mt-1 break-all">
            Mô hình: {moderator.model} · Phiên bản chấm: {moderator.prompt_version}
          </p>
        </details>
      </div>
      <p className="text-sm text-[#45303F]">
        Quyết định:{' '}
        <strong className="font-semibold">{moderator.decision === 'resolved' ? 'Chốt điểm' : 'Chuyển giáo viên'}</strong>
        {moderator.repairs > 0 && ` · AI sửa kết quả ${moderator.repairs} lần`}
        {!moderator.valid && ' · kết quả không hợp lệ'}
      </p>
      {moderator.rationale && <p className="text-sm leading-relaxed text-[#45303F]">{moderator.rationale}</p>}
      {moderator.escalate_reason && (
        <p className="text-sm text-amber-900 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
          Lý do chuyển: {moderator.escalate_reason}
        </p>
      )}
      {moderator.validation_error && (
        <p className="text-xs text-rose-800">Lỗi khi kiểm tra kết quả: {moderator.validation_error}</p>
      )}

      {moderator.criteria.length > 0 && (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-[#75606F]">
              <th className="py-1 font-semibold">Tiêu chí</th>
              <th className="py-1 font-semibold">A</th>
              <th className="py-1 font-semibold">B</th>
              <th className="py-1 font-semibold">Moderator</th>
            </tr>
          </thead>
          <tbody>
            {moderator.criteria.map((c) => {
              const flagged = moderator.out_of_range.includes(c.criterion);
              return (
                <tr key={c.criterion} className="border-t border-[#F3E3E3] align-top">
                  <td className="py-1.5 pr-2 font-semibold text-[#45303F]">{CRITERION_NAMES[c.criterion]}</td>
                  <td className="py-1.5 tabular-nums">{a?.criteria_bands[c.criterion]}</td>
                  <td className="py-1.5 tabular-nums">{b?.criteria_bands[c.criterion]}</td>
                  <td className="py-1.5 font-semibold tabular-nums text-[#C73C78]">
                    {c.band.toFixed(1)}
                    {flagged && (
                      <span className="block text-xs font-normal text-amber-900">
                        Ngoài khoảng hai giám khảo. Giải thích: {c.out_of_range_justification}
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      <div>
        <div className="text-sm font-semibold text-[#45303F] mb-1">Dẫn chứng moderator viện dẫn</div>
        {moderator.citations.length === 0 ? (
          <p className="text-sm text-[#75606F]">Không có dẫn chứng.</p>
        ) : (
          <ul className="space-y-1">
            {moderator.citations.map((c, i) => (
              <li key={i} className="text-sm text-[#45303F]">
                <span className="font-semibold">
                  Giám khảo {c.examiner} · {CRITERION_NAMES[c.criterion]} · #{c.evidence_index}:
                </span>{' '}
                <span className="italic">"{c.quote}"</span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <p className="text-xs text-[#75606F] flex items-start gap-1">
        <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" /> {disclaimer}
      </p>
    </section>
  );
};
