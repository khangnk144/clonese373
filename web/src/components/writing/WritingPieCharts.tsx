import React from 'react';
import { SERIES_COLORS, TEXT_COLOR, formatNumber, type ChartData } from './chart-geometry';
import { WritingChartLegend } from './WritingChartLegend';

const SIZE = 250;
const CENTER = SIZE / 2;
const RADIUS = 78;

function point(angle: number, r: number): [number, number] {
  return [CENTER + r * Math.sin(angle), CENTER - r * Math.cos(angle)];
}

function slicePath(from: number, to: number): string {
  const [x1, y1] = point(from, RADIUS);
  const [x2, y2] = point(to, RADIUS);
  const large = to - from > Math.PI ? 1 : 0;
  return `M${CENTER} ${CENTER}L${x1} ${y1}A${RADIUS} ${RADIUS} 0 ${large} 1 ${x2} ${y2}Z`;
}

/** One pie per series column (e.g. each year), slices start at 12 o'clock and run clockwise in row order. */
export const WritingPieCharts: React.FC<{ data: ChartData; unit: string; ariaLabel: string }> = ({
  data,
  unit,
  ariaLabel,
}) => {
  const isPercent = unit.trim() === '%';
  return (
    <div className="space-y-2" role="group" aria-label={ariaLabel}>
      <div className="grid grid-cols-1 sm:grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-2">
        {data.series.map((pie) => {
          const total = pie.values.reduce((a, b) => a + b, 0) || 1;
          let acc = 0;
          return (
            <svg
              key={pie.name}
              viewBox={`0 0 ${SIZE} ${SIZE}`}
              role="img"
              aria-label={`${pie.name}: ${data.categories.map((c, i) => `${c} ${formatNumber(pie.values[i])}${isPercent ? '%' : ''}`).join(', ')}`}
              className="w-full max-w-[280px] mx-auto"
              fontSize="13"
            >
              <text x={CENTER} y="18" textAnchor="middle" fontWeight="700" fontSize="15" fill={TEXT_COLOR}>
                {pie.name}
              </text>
              {pie.values.map((v, i) => {
                const from = (acc / total) * 2 * Math.PI;
                acc += v;
                const to = (acc / total) * 2 * Math.PI;
                const mid = (from + to) / 2;
                const [lx, ly] = point(mid, RADIUS + 20);
                const share = isPercent ? v : (v / total) * 100;
                return (
                  <g key={data.categories[i]}>
                    {v > 0 && (
                      <path
                        d={to - from >= 2 * Math.PI - 1e-6 ? `M${CENTER} ${CENTER - RADIUS}a${RADIUS} ${RADIUS} 0 1 1 -0.01 0z` : slicePath(from, to)}
                        fill={SERIES_COLORS[i % 4]}
                        stroke="#fff"
                        strokeWidth="2"
                      />
                    )}
                    {v > 0 && (
                      <text x={lx} y={ly + 4} textAnchor="middle" fontWeight="600" fill={TEXT_COLOR}>
                        {formatNumber(Math.round(share * 10) / 10)}%
                      </text>
                    )}
                  </g>
                );
              })}
            </svg>
          );
        })}
      </div>
      <WritingChartLegend names={data.categories} withMarkers={false} />
    </div>
  );
};
