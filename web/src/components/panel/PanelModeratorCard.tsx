import React from 'react';
import { AlertTriangle, Scale } from 'lucide-react';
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
    <section className="p-5 rounded-2xl border border-[#FFCCD9] bg-[#FFF9FC] space-y-4" aria-label="Moderator">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-extrabold text-[#5B2B3F] flex items-center gap-2">
          <Scale className="w-4 h-4 text-[#E04A86]" /> Moderator
        </h3>
        <span className="text-[10px] font-mono text-[#8B6275] break-all">
          {moderator.model} · {moderator.prompt_version}
        </span>
      </div>
      <p className="text-xs text-[#5B2B3F]">
        Quyết định:{' '}
        <strong>{moderator.decision === 'resolved' ? 'Chốt điểm' : 'Chuyển giáo viên'}</strong>
        {moderator.repairs > 0 && ` · ${moderator.repairs} lần sửa đầu ra`}
        {!moderator.valid && ' · đầu ra không hợp lệ'}
      </p>
      {moderator.rationale && <p className="text-xs leading-relaxed text-[#5B2B3F]">{moderator.rationale}</p>}
      {moderator.escalate_reason && (
        <p className="text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
          Lý do chuyển: {moderator.escalate_reason}
        </p>
      )}
      {moderator.validation_error && (
        <p className="text-[11px] text-rose-800">Lỗi kiểm tra đầu ra: {moderator.validation_error}</p>
      )}

      {moderator.criteria.length > 0 && (
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-[#8B6275]">
              <th className="py-1 font-bold">Tiêu chí</th>
              <th className="py-1 font-bold">A</th>
              <th className="py-1 font-bold">B</th>
              <th className="py-1 font-bold">Moderator</th>
            </tr>
          </thead>
          <tbody>
            {moderator.criteria.map((c) => {
              const flagged = moderator.out_of_range.includes(c.criterion);
              return (
                <tr key={c.criterion} className="border-t border-[#FFE0EC] align-top">
                  <td className="py-1.5 font-bold text-[#5B2B3F]">{CRITERION_NAMES[c.criterion]}</td>
                  <td className="py-1.5 font-mono">{a?.criteria_bands[c.criterion]}</td>
                  <td className="py-1.5 font-mono">{b?.criteria_bands[c.criterion]}</td>
                  <td className="py-1.5 font-mono font-extrabold text-[#E04A86]">
                    {c.band.toFixed(1)}
                    {flagged && (
                      <span className="block text-[10px] font-sans font-normal text-amber-900">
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
        <div className="text-[10px] font-bold text-[#E04A86] uppercase mb-1">Dẫn chứng moderator viện dẫn</div>
        {moderator.citations.length === 0 ? (
          <p className="text-[11px] text-[#8B6275]">Không có dẫn chứng.</p>
        ) : (
          <ul className="space-y-1">
            {moderator.citations.map((c, i) => (
              <li key={i} className="text-xs text-[#5B2B3F]">
                <span className="font-bold">
                  Giám khảo {c.examiner} · {CRITERION_NAMES[c.criterion]} · #{c.evidence_index}:
                </span>{' '}
                <span className="italic font-serif">"{c.quote}"</span>{' '}
                <span className="font-mono text-[10px] text-[#8B6275]">
                  [{c.start_char}–{c.end_char}]
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <p className="text-[10px] text-[#8B6275] flex items-start gap-1">
        <AlertTriangle className="w-3 h-3 text-amber-500 shrink-0 mt-0.5" /> {disclaimer}
      </p>
    </section>
  );
};
