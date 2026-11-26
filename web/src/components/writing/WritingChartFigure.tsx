import React, { useId, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import type { WritingChart } from '../../types/usecases';
import { describeChart, parseChart } from './chart-geometry';
import { WritingCartesianChart } from './WritingCartesianChart';
import { WritingPieCharts } from './WritingPieCharts';
import { WritingChartTable } from './WritingChartTable';

const KIND_LABEL: Record<WritingChart['chart_type'], string> = {
  line: 'Line graph',
  bar: 'Bar chart',
  pie: 'Pie charts',
  table: 'Table',
};

/** Exam-style figure for one Task 1 chart: the drawing, with the raw numbers behind a toggle. */
export const WritingChartFigure: React.FC<{ chart: WritingChart }> = ({ chart }) => {
  const [showTable, setShowTable] = useState(false);
  const tableId = useId();
  const descId = useId();
  const kind = chart.chart_type;
  const data = kind === 'table' ? null : parseChart(chart);

  // Tables, and any chart whose numbers cannot be drawn, are shown as the data table itself.
  if (kind === 'table' || !data) return <WritingChartTable chart={chart} />;

  const ariaLabel = `${KIND_LABEL[kind]}: ${chart.title}. Đơn vị: ${chart.unit}. ${data.series
    .map((s) => s.name)
    .join(', ')}.`;

  return (
    <figure className="rounded-2xl border border-[#EADDE3] bg-white p-3 sm:p-4 m-0 space-y-3">
      <figcaption className="text-center">
        <div className="text-sm font-bold text-[#3F2A35] leading-snug">{chart.title}</div>
        <div className="text-[11px] text-[#8B6275]">Đơn vị: {chart.unit}</div>
      </figcaption>

      {kind === 'pie' ? (
        <WritingPieCharts data={data} unit={chart.unit} ariaLabel={ariaLabel} />
      ) : (
        <WritingCartesianChart
          kind={kind}
          data={data}
          xLabel={chart.columns[0]}
          unit={chart.unit}
          ariaLabel={ariaLabel}
          describedBy={descId}
        />
      )}
      {kind !== 'pie' && (
        <p id={descId} className="sr-only">
          {describeChart(data, chart.unit)}
        </p>
      )}

      <div className="pt-1 border-t border-[#F3E3E3]">
        <button
          type="button"
          aria-expanded={showTable}
          aria-controls={tableId}
          onClick={() => setShowTable((v) => !v)}
          className="flex items-center gap-1 mx-auto text-xs font-bold text-[#C73C78] hover:underline"
        >
          <ChevronDown className={`w-3.5 h-3.5 transition-transform ${showTable ? 'rotate-180' : ''}`} />
          {showTable ? 'Ẩn bảng số liệu' : 'Xem bảng số liệu'}
        </button>
        <div id={tableId} hidden={!showTable} className="mt-2">
          {showTable && <WritingChartTable chart={chart} />}
        </div>
      </div>
    </figure>
  );
};
