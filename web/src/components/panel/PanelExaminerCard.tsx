import React from 'react';
import { AlertTriangle } from 'lucide-react';
import type { PanelExaminerResult, WritingCriterionId } from '../../types/usecases';
import { CRITERION_NAMES } from '../../services/writingLabels';
import { WritingEssayView } from '../writing/WritingEssayView';

interface Props {
  examiner: PanelExaminerResult;
  essay: string;
  disclaimer: string;
  active: WritingCriterionId | null;
  onSelect: (criterion: WritingCriterionId | null) => void;
  diffs: Record<string, number>;
}

const FOCUS: Record<string, string> = {
  A: 'Nhấn mạnh Task Response/Achievement và Coherence',
  B: 'Nhấn mạnh Lexical Resource và Grammatical Range/Accuracy',
};

/** One examiner: bands per criterion, evidence highlighted in the stored essay, own model/prompt. */
export const PanelExaminerCard: React.FC<Props> = ({ examiner, essay, disclaimer, active, onSelect, diffs }) => {
  const criteria = examiner.assessment.criteria;
  const current = criteria.find((c) => c.criterion === active);
  return (
    <section className="p-4 sm:p-5 rounded-2xl border border-[#F3E3E3] bg-white space-y-4" aria-label={`Giám khảo ${examiner.examiner_id}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-0.5">
          <h3 className="font-display text-lg font-bold text-[#45303F]">Giám khảo {examiner.examiner_id}</h3>
          <p className="text-sm text-[#75606F]">{FOCUS[examiner.examiner_id]}</p>
          <details className="text-xs text-[#75606F]">
            <summary className="cursor-pointer">Chi tiết kỹ thuật</summary>
            <p className="mt-1 break-all">
              Mô hình: {examiner.model} · Phiên bản chấm: {examiner.prompt_version}
            </p>
            <p className="break-all" title="Dấu vân tay (sha256) của dữ liệu giám khảo này nhận, dùng để kiểm chứng hai bên chấm cùng một bài">
              Mã kiểm chứng đầu vào: {examiner.input_sha256.slice(0, 16)}…
            </p>
          </details>
        </div>
        <div className="text-right shrink-0">
          {examiner.overall_band !== null ? (
            <>
              <span className="block text-3xl font-bold tabular-nums text-[#C73C78]">{examiner.overall_band.toFixed(1)}</span>
              <span className="block text-xs text-[#75606F]">Overall (ước lượng)</span>
            </>
          ) : (
            <span className="block text-sm text-amber-900">Chờ giáo viên duyệt</span>
          )}
        </div>
      </div>

      <ul className="space-y-1.5">
        {criteria.map((c) => {
          const diff = diffs[c.criterion] ?? 0;
          const selected = active === c.criterion;
          return (
            <li key={c.criterion}>
              <button
                type="button"
                onClick={() => onSelect(selected ? null : c.criterion)}
                aria-pressed={selected}
                className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl border text-left text-sm ${
                  selected ? 'bg-[#FFF5F8] border-[#C73C78]' : 'bg-white border-[#F3E3E3] hover:border-[#C73C78]/50'
                }`}
              >
                <span className="font-semibold text-[#45303F]">{CRITERION_NAMES[c.criterion]}</span>
                <span className="flex items-center gap-2">
                  {diff >= 1 && (
                    <span className="px-1.5 py-0.5 rounded-full bg-amber-100 text-amber-900 text-xs font-semibold">
                      lệch {diff.toFixed(1)}
                    </span>
                  )}
                  <span className="font-semibold tabular-nums text-[#C73C78]">{c.band !== null ? `Band ${c.band}` : '—'}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>

      {current ? (
        <div className="space-y-2 text-sm text-[#45303F]">
          <p className="leading-relaxed">{current.comment}</p>
          <ul className="space-y-1">
            {current.evidence.map((e, i) => (
              <li key={i} className="italic">
                Dẫn chứng {i}: "{e.quote}"
              </li>
            ))}
          </ul>
          <p className="text-xs text-[#75606F] break-words">Band descriptors: {current.descriptor_refs.join(', ')}</p>
        </div>
      ) : (
        <p className="text-sm text-[#75606F]">Bấm một tiêu chí để xem nhận xét và tô sáng dẫn chứng trong bài.</p>
      )}

      <WritingEssayView essay={essay} evidence={current?.evidence ?? []} />

      <p className="text-xs text-[#75606F] flex items-start gap-1">
        <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" /> {disclaimer}
      </p>
    </section>
  );
};
