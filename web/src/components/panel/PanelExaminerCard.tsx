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
    <section className="p-5 rounded-2xl border border-[#FFE0EC] bg-white space-y-4" aria-label={`Giám khảo ${examiner.examiner_id}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-0.5">
          <h3 className="font-extrabold text-[#5B2B3F]">Giám khảo {examiner.examiner_id}</h3>
          <p className="text-[11px] text-[#8B6275]">{FOCUS[examiner.examiner_id]}</p>
          <p className="text-[10px] font-mono text-[#8B6275] break-all">
            {examiner.model} · {examiner.prompt_version}
          </p>
          <p className="text-[10px] font-mono text-[#8B6275] break-all" title="sha256 của toàn bộ input của giám khảo này">
            input sha256: {examiner.input_sha256.slice(0, 16)}…
          </p>
        </div>
        <div className="text-right shrink-0">
          {examiner.overall_band !== null ? (
            <>
              <span className="block text-3xl font-mono font-extrabold text-[#E04A86]">{examiner.overall_band.toFixed(1)}</span>
              <span className="block text-[10px] text-[#8B6275]">Overall (ước lượng)</span>
            </>
          ) : (
            <span className="block text-xs text-amber-900">Chờ giáo viên duyệt</span>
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
                className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl border text-left text-xs ${
                  selected ? 'bg-[#FFEBF3] border-[#FF6FA5]' : 'bg-[#FFF9FC] border-[#FFE6F0] hover:border-[#FFB8D2]'
                }`}
              >
                <span className="font-bold text-[#5B2B3F]">{CRITERION_NAMES[c.criterion]}</span>
                <span className="flex items-center gap-2">
                  {diff >= 1 && (
                    <span className="px-1.5 py-0.5 rounded-full bg-amber-100 text-amber-900 text-[10px] font-bold">
                      lệch {diff.toFixed(1)}
                    </span>
                  )}
                  <span className="font-mono font-extrabold text-[#E04A86]">{c.band !== null ? `Band ${c.band}` : '—'}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>

      {current ? (
        <div className="space-y-2 text-xs text-[#5B2B3F]">
          <p className="leading-relaxed">{current.comment}</p>
          <ul className="space-y-1">
            {current.evidence.map((e, i) => (
              <li key={i} className="italic font-serif">
                Dẫn chứng {i}: "{e.quote}"
              </li>
            ))}
          </ul>
          <p className="text-[10px] font-mono text-[#8B6275] break-all">Band descriptors: {current.descriptor_refs.join(', ')}</p>
        </div>
      ) : (
        <p className="text-[11px] text-[#8B6275]">Bấm một tiêu chí để xem nhận xét và tô sáng dẫn chứng trong bài.</p>
      )}

      <WritingEssayView essay={essay} evidence={current?.evidence ?? []} />

      <p className="text-[10px] text-[#8B6275] flex items-start gap-1">
        <AlertTriangle className="w-3 h-3 text-amber-500 shrink-0 mt-0.5" /> {disclaimer}
      </p>
    </section>
  );
};
