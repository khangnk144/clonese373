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
    className={`text-left p-4 sm:p-5 rounded-2xl border space-y-3 transition-colors ${
      active ? 'bg-[#FFF5F8] border-[#C73C78]' : 'bg-white border-[#F3E3E3] hover:border-[#C73C78]/50'
    }`}
  >
    <div className="flex items-start justify-between gap-2">
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={active}
        aria-label={`Tô sáng dẫn chứng của ${CRITERION_NAMES[c.criterion]}`}
        className="text-left font-semibold text-sm text-[#45303F] cursor-pointer underline-offset-2 hover:underline"
      >
        {CRITERION_NAMES[c.criterion]}
      </button>
      <span className="text-right shrink-0">
        {c.band !== null ? (
          <>
            <span className="block text-lg font-bold tabular-nums text-[#C73C78]">Band {c.band}</span>
            <span className="block text-xs text-[#75606F]">AI ước lượng</span>
          </>
        ) : (
          <span className="block text-xs text-amber-900">Chờ giáo viên duyệt</span>
        )}
      </span>
    </div>
    <p className="text-sm text-[#45303F] leading-relaxed">{c.comment}</p>
    <div>
      <div className="text-xs font-semibold text-[#75606F] mb-1">
        Dẫn chứng ({c.evidence.length}){active ? ', đang tô sáng trong bài' : ', bấm tên tiêu chí để tô sáng trong bài'}
      </div>
      <ul className="space-y-1">
        {c.evidence.map((e, i) => (
          <li key={i} className="text-sm italic text-[#45303F]">
            "{e.quote}"
          </li>
        ))}
      </ul>
    </div>
    <div className="text-xs text-[#75606F] flex items-start gap-1 break-words">
      <BookOpen className="w-3.5 h-3.5 shrink-0 mt-0.5" />
      <span>Band descriptors: {c.descriptor_refs.join(', ')}</span>
    </div>
    <p className="text-xs text-[#75606F] flex items-start gap-1">
      <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" /> {disclaimer}
    </p>
  </div>
);
