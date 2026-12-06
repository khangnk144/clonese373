import React, { useId } from 'react';
import type { WritingMapChart, WritingProcessChart } from '../../types/usecases';
import { describeMap, describeProcess } from './diagram-text';
import { WritingMapDiagram } from './WritingMapDiagram';
import { WritingProcessDiagram } from './WritingProcessDiagram';

/** Exam-style figure for a Task 1 process diagram or map: caption, drawing and a hidden text description. */
export const WritingDiagramFigure: React.FC<{ chart: WritingProcessChart | WritingMapChart }> = ({ chart }) => {
  const descId = useId();
  const isMap = chart.chart_type === 'map';
  const description = isMap ? describeMap(chart) : describeProcess(chart);
  const ariaLabel = `${isMap ? 'Map' : 'Process diagram'}: ${chart.title}.`;
  return (
    <figure className="rounded-2xl border border-[#EADDE3] bg-white p-3 sm:p-4 m-0 space-y-3">
      <figcaption className="text-center text-sm font-bold text-[#3F2A35] leading-snug">{chart.title}</figcaption>
      {isMap ? (
        <WritingMapDiagram chart={chart} ariaLabel={ariaLabel} describedBy={descId} />
      ) : (
        <WritingProcessDiagram chart={chart} ariaLabel={ariaLabel} describedBy={descId} />
      )}
      <p id={descId} className="sr-only">{description}</p>
    </figure>
  );
};
