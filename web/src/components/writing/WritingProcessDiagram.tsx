import React, { useId } from 'react';
import type { WritingProcessChart } from '../../types/usecases';
import { TEXT_COLOR } from './chart-geometry';
import { CAPTION_LINE, LABEL_LINE, layoutProcess } from './process-layout';

export const GROUP_FILLS = ['#FFFFFF', '#E4E4E4', '#C9C9C9'] as const;
const INK = '#262626';
const MIN_WIDTH = 520; // narrower screens scroll sideways instead of shrinking the text further

/** Exam-style process diagram: boxed stages joined by arrows; cycles sit on a ring, flows on a grid. */
export const WritingProcessDiagram: React.FC<{
  chart: WritingProcessChart;
  ariaLabel: string;
  describedBy: string;
}> = ({ chart, ariaLabel, describedBy }) => {
  const markerId = `arrow${useId().replace(/:/g, '')}`;
  const { width, height, boxes, arrows } = layoutProcess(chart);
  const grouped = chart.groups.length > 0;

  return (
    <div className="space-y-2">
      <div className="overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label={ariaLabel}
          aria-describedby={describedBy}
          className="block mx-auto w-full"
          style={{ minWidth: Math.min(width, MIN_WIDTH), maxWidth: width }}
          fontFamily="Arial, Helvetica, sans-serif"
        >
          <defs>
            <marker id={markerId} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
              <path d="M0 0L10 5L0 10z" fill={INK} />
            </marker>
          </defs>
          {arrows.map((a, i) => (
            <line key={i} x1={a.x1} y1={a.y1} x2={a.x2} y2={a.y2} stroke={INK} strokeWidth="1.8" markerEnd={`url(#${markerId})`} />
          ))}
          {boxes.map((b) => (
              <g key={b.id}>
                <rect x={b.x} y={b.y} width={b.w} height={b.h} rx="7" fill={GROUP_FILLS[b.group] ?? '#FFFFFF'} stroke={INK} strokeWidth="1.6" />
                <text textAnchor="middle" fill={INK} fontSize="13" fontWeight="700">
                  {b.label.map((line, i) => (
                    <tspan key={i} x={b.x + b.w / 2} y={b.labelY + i * LABEL_LINE}>{line}</tspan>
                  ))}
                </text>
                <text textAnchor="middle" fill="#4A4A4A" fontSize="11">
                  {b.caption.map((line, i) => (
                    <tspan key={i} x={b.x + b.w / 2} y={b.captionY + i * CAPTION_LINE}>{line}</tspan>
                  ))}
                </text>
                {b.badge !== null && (
                  <g>
                    <circle cx={b.x} cy={b.y} r="10" fill={INK} />
                    <text x={b.x} y={b.y + 4} textAnchor="middle" fill="#fff" fontSize="11" fontWeight="700">{b.badge}</text>
                  </g>
                )}
              </g>
          ))}
        </svg>
      </div>
      {grouped && (
        <ul className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs" style={{ color: TEXT_COLOR }}>
          {chart.groups.map((g, i) => (
            <li key={g.id} className="flex items-center gap-1.5">
              <svg width="18" height="12" aria-hidden="true">
                <rect x="1" y="1" width="16" height="10" rx="2" fill={GROUP_FILLS[i]} stroke={INK} strokeWidth="1.2" />
              </svg>
              {g.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};
