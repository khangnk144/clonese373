import React, { useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import type { WritingAssessment } from '../../types/usecases';
import { WritingCriterionCard } from './WritingCriterionCard';
import { WritingEssayView } from './WritingEssayView';
import { WritingCorrections } from './WritingCorrections';
import { WritingFlags } from './WritingFlags';

export const WritingResult: React.FC<{ assessment: WritingAssessment }> = ({ assessment }) => {
  const [activeIdx, setActiveIdx] = useState<number | null>(0);
  const active = activeIdx === null ? undefined : assessment.criteria[activeIdx];

  return (
    <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#FFE0EC] pb-6">
        <div className="space-y-1">
          <h2 className="text-2xl font-extrabold text-[#5B2B3F]">Kết quả chấm bài</h2>
          <p className="text-xs font-mono text-[#8B6275]">{assessment.word_count} từ (máy chủ đếm)</p>
        </div>
        <div className="text-center sm:text-right p-4 rounded-2xl bg-gradient-to-br from-[#FFF0F6] to-[#FFEBF3] border border-[#FFCCD9] max-w-xs">
          <span className="text-xs font-bold text-[#8B6275] uppercase tracking-wider block">Overall band (ước lượng)</span>
          {assessment.overall_band !== null ? (
            <span className="text-4xl font-extrabold font-mono text-[#E04A86]">{assessment.overall_band.toFixed(1)}</span>
          ) : (
            <span className="text-sm font-extrabold text-amber-900 block">
              {assessment.band_review?.label ?? 'Đang chờ giáo viên duyệt'}
            </span>
          )}
          {assessment.band_review && assessment.overall_band !== null && (
            <span className="text-[11px] font-bold text-[#8B6275] block">{assessment.band_review.label}</span>
          )}
          <span className="text-[10px] text-[#8B6275] mt-1 flex items-start gap-1 text-left">
            <AlertTriangle className="w-3 h-3 text-amber-500 shrink-0 mt-0.5" /> {assessment.disclaimer}
          </span>
        </div>
      </div>

      <WritingFlags assessment={assessment} />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {assessment.criteria.map((c, i) => (
          <WritingCriterionCard
            key={c.criterion}
            criterion={c}
            disclaimer={assessment.disclaimer}
            active={activeIdx === i}
            onSelect={() => setActiveIdx(activeIdx === i ? null : i)}
          />
        ))}
      </div>

      <div className="space-y-2">
        <h3 className="font-extrabold text-sm text-[#5B2B3F]">Bài làm đã lưu</h3>
        <p className="text-[11px] text-[#8B6275]">
          Đây là bản bài làm máy chủ đã chấm (đã loại khoảng trắng thừa ở đầu/cuối). Bấm một tiêu chí để xem các câu
          được trích làm dẫn chứng.
        </p>
        <WritingEssayView essay={assessment.essay} evidence={active?.evidence ?? []} />
      </div>

      <WritingCorrections corrections={assessment.corrections} />
    </div>
  );
};
