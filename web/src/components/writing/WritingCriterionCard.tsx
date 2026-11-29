import React from 'react';
import { AlertTriangle, BookOpen } from 'lucide-react';
import type { WritingCriterion } from '../../types/usecases';
import { CRITERION_NAMES } from '../../services/writingLabels';

interface Props {
  criterion: WritingCriterion;
  disclaimer: string;
  active: boolean;
  onSelect: () => void;
}

/** The criterion name is a button that highlights this criterion's quotes inside the essay. The disclaimer sits next to the band. */
export const WritingCriterionCard: React.FC<Props> = ({ criterion: c, disclaimer, active, onSelect }) => (
  <div
    className={`text-left p-5 rounded-2xl border space-y-3 transition-colors ${
      active ? 'bg-[#FFEBF3] border-[#FF6FA5]' : 'bg-[#FFF9FC] border-[#FFE6F0] hover:border-[#FFB8D2]'
    }`}
  >
    <div className="flex items-start justify-between gap-2">
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={active}
        aria-label={`Tô sáng dẫn chứng của ${CRITERION_NAMES[c.criterion]}`}
        className="text-left font-extrabold text-sm text-[#5B2B3F] cursor-pointer underline-offset-2 hover:underline"
      >
        {CRITERION_NAMES[c.criterion]}
      </button>
      <span className="text-right shrink-0">
        {c.band !== null ? (
          <>
            <span className="block text-lg font-mono font-extrabold text-[#E04A86]">Band {c.band}</span>
            <span className="block text-[10px] text-[#8B6275]">Ước lượng</span>
          </>
        ) : (
          <span className="block text-[10px] text-amber-900">Chờ giáo viên duyệt</span>
        )}
      </span>
    </div>
    <p className="text-xs text-[#5B2B3F] leading-relaxed">{c.comment}</p>
    <div>
      <div className="text-[10px] font-bold text-[#E04A86] uppercase mb-1">
        Dẫn chứng ({c.evidence.length}) {active ? '- đang tô sáng trong bài' : '- bấm tên tiêu chí để tô sáng trong bài'}
      </div>
      <ul className="space-y-1">
        {c.evidence.map((e, i) => (
          <li key={i} className="text-xs italic text-[#5B2B3F] font-serif">
            "{e.quote}"
          </li>
        ))}
      </ul>
    </div>
    <div className="text-[10px] font-mono text-[#8B6275] flex items-start gap-1 break-all">
      <BookOpen className="w-3 h-3 text-[#E04A86] shrink-0 mt-0.5" />
      <span>Band descriptors: {c.descriptor_refs.join(', ')}</span>
    </div>
    <p className="text-[10px] text-[#8B6275] flex items-start gap-1">
      <AlertTriangle className="w-3 h-3 text-amber-500 shrink-0 mt-0.5" /> {disclaimer}
    </p>
  </div>
);
