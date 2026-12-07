import React from 'react';
import { Clock, Info } from 'lucide-react';
import type { WritingItemView } from '../../types/usecases';
import { TASK_TYPE_NAMES, questionTypeName } from '../../services/writingLabels';
import { WritingChartFigure } from './WritingChartFigure';
import { WritingDiagramFigure } from './WritingDiagramFigure';

export const WritingPromptCard: React.FC<{ item: WritingItemView }> = ({ item }) => (
  <div className="space-y-4">
    <div className="flex flex-wrap items-center gap-2">
      <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FFF5F8] text-[#C73C78]">
        {TASK_TYPE_NAMES[item.task_type]}
      </span>
      <span className="text-sm text-[#75606F]">{questionTypeName(item.question_type)}</span>
      <span className="text-sm text-[#75606F] tabular-nums">Tối thiểu {item.min_words} từ</span>
      <span className="text-sm text-[#75606F] flex items-center gap-1 tabular-nums">
        <Clock className="w-4 h-4" /> Gợi ý {item.time_minutes} phút
      </span>
    </div>

    <div className="p-4 rounded-2xl bg-[#FFFCFA] border border-[#F3E3E3] space-y-1.5">
      <span className="text-sm font-semibold text-[#45303F]">Đề bài</span>
      <p className="text-sm text-[#45303F] leading-relaxed whitespace-pre-line">{item.prompt}</p>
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
      <p className="text-xs text-[#75606F] flex items-start gap-1.5">
        <Info className="w-4 h-4 shrink-0 text-[#C73C78]" /> {item.data_note}
      </p>
    )}
  </div>
);
