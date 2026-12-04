import React from 'react';
import { Clock, Info } from 'lucide-react';
import type { WritingItemView } from '../../types/usecases';
import { TASK_TYPE_NAMES, questionTypeName } from '../../services/writingLabels';
import { WritingChartFigure } from './WritingChartFigure';
import { WritingDiagramFigure } from './WritingDiagramFigure';

export const WritingPromptCard: React.FC<{ item: WritingItemView }> = ({ item }) => (
  <div className="space-y-4">
    <div className="flex flex-wrap items-center gap-2">
      <span className="px-2.5 py-0.5 rounded-full text-xs font-extrabold uppercase bg-[#FFF0F6] text-[#E04A86] border border-[#FFCCD9]">
        {TASK_TYPE_NAMES[item.task_type]}
      </span>
      <span className="text-xs text-[#8B6275]">{questionTypeName(item.question_type)}</span>
      <span className="text-xs text-[#8B6275]">· Tối thiểu {item.min_words} từ</span>
      <span className="text-xs text-[#8B6275] flex items-center gap-1">
        <Clock className="w-3 h-3" /> Gợi ý {item.time_minutes} phút
      </span>
    </div>

    <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-1">
      <span className="text-[11px] font-bold text-[#8B6275] uppercase">Đề bài:</span>
      <p className="text-sm font-semibold text-[#5B2B3F] whitespace-pre-line">{item.prompt}</p>
    </div>

    {item.charts && item.charts.length > 0 && (
      // Two maps sit side by side when each gets at least 480px, otherwise they stack.
      <div className={item.question_type === 'map' ? 'grid gap-3 grid-cols-[repeat(auto-fit,minmax(min(100%,480px),1fr))]' : 'space-y-3'}>
        {item.charts.map((chart, i) =>
          chart.chart_type === 'process' || chart.chart_type === 'map' ? (
            <WritingDiagramFigure key={i} chart={chart} />
          ) : (
            <WritingChartFigure key={i} chart={chart} />
          ),
        )}
      </div>
    )}

    {item.data_note && (
      <p className="text-[11px] text-[#8B6275] flex items-start gap-1.5">
        <Info className="w-3.5 h-3.5 shrink-0 mt-0.5 text-[#E04A86]" /> {item.data_note}
      </p>
    )}
  </div>
);
