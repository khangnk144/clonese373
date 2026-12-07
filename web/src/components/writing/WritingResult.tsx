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
    <div className="bg-white border border-[#F3E3E3] rounded-2xl p-5 sm:p-8 space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#F3E3E3] pb-6">
        <div className="space-y-1">
          <h2 className="font-display text-2xl font-bold text-[#45303F]">Kết quả chấm bài</h2>
          <p className="text-sm text-[#75606F] tabular-nums">{assessment.word_count} từ (máy chủ đếm)</p>
        </div>
        <div className="text-center sm:text-right p-4 rounded-2xl bg-[#FFF5F8] max-w-xs">
          <span className="text-sm font-semibold text-[#75606F] block">Overall band (ước lượng)</span>
          {assessment.overall_band !== null ? (
            <span className="text-4xl font-bold tabular-nums text-[#C73C78]">{assessment.overall_band.toFixed(1)}</span>
          ) : (
            <span className="text-sm font-extrabold text-amber-900 block">
              {assessment.band_review?.label ?? 'Đang chờ giáo viên duyệt'}
            </span>
          )}
          {assessment.band_review && assessment.overall_band !== null && (
            <span className="text-xs font-semibold text-[#75606F] block">{assessment.band_review.label}</span>
          )}
          <span className="text-xs text-[#75606F] mt-2 flex items-start gap-1 text-left">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" /> {assessment.disclaimer}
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
        <h3 className="font-display text-lg font-bold text-[#45303F]">Bài làm đã lưu</h3>
        <p className="text-sm text-[#75606F]">
          Đây là bài làm đã được chấm. Bấm tên một tiêu chí để tô sáng các câu được trích làm dẫn chứng.
        </p>
        <WritingEssayView essay={assessment.essay} evidence={active?.evidence ?? []} />
      </div>

      <WritingCorrections corrections={assessment.corrections} />
    </div>
  );
};
