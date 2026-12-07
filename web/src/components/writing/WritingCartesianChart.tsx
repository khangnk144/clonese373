import React from 'react';
import {
  AXIS_COLOR,
  GRID_COLOR,
  MARKER_SHAPES,
  SERIES_COLORS,
  TEXT_COLOR,
  formatNumber,
  markerPath,
  niceScale,
  type ChartData,
} from './chart-geometry';
import { WritingChartLegend } from './WritingChartLegend';
import { useElementWidth } from './use-element-width';

interface Props {
  kind: 'line' | 'bar';
  data: ChartData;
  xLabel: string;
  unit: string;
  ariaLabel: string;
  /** id of a visually hidden element that lists every value. */
  describedBy: string;
}

const MARGIN = { top: 14, right: 14, bottom: 46, left: 58 };

/** Line graph or grouped bar chart drawn as SVG at the container's real width. */
export const WritingCartesianChart: React.FC<Props> = ({ kind, data, xLabel, unit, ariaLabel, describedBy }) => {
  const { ref, width } = useElementWidth<HTMLDivElement>();
  const height = width < 480 ? 280 : 340;
  const plotW = Math.max(width - MARGIN.left - MARGIN.right, 80);
  const plotH = height - MARGIN.top - MARGIN.bottom;
  const maxUnitChars = Math.floor(plotH / 6.4);
  const { max, ticks } = niceScale(Math.max(...data.series.flatMap((s) => s.values)));
  const n = data.categories.length;
  const band = plotW / n;
  const y = (v: number) => MARGIN.top + plotH - (v / max) * plotH;
  const cx = (i: number) => MARGIN.left + band * (i + 0.5);

  const groupW = band * 0.72;
  const barW = Math.min(groupW / data.series.length, 44);
  const barsW = barW * data.series.length;
  const showBarValues = barW >= 22;

  return (
    <div ref={ref} className="w-full space-y-2">
      <WritingChartLegend names={data.series.map((s) => s.name)} withMarkers={kind === 'line'} />
      <svg width={width} height={height} role="img" aria-label={ariaLabel} aria-describedby={describedBy} className="block" fontSize="12">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={MARGIN.left} x2={MARGIN.left + plotW} y1={y(t)} y2={y(t)} stroke={t === 0 ? AXIS_COLOR : GRID_COLOR} />
            <text x={MARGIN.left - 8} y={y(t) + 4} textAnchor="end" fill={AXIS_COLOR}>
              {formatNumber(t)}
            </text>
          </g>
        ))}
        <line x1={MARGIN.left} x2={MARGIN.left} y1={MARGIN.top} y2={MARGIN.top + plotH} stroke={AXIS_COLOR} />

        {data.categories.map((c, i) => (
          <text key={c} x={cx(i)} y={MARGIN.top + plotH + 18} textAnchor="middle" fill={TEXT_COLOR}>
            {c}
          </text>
        ))}
        <text x={MARGIN.left + plotW / 2} y={height - 6} textAnchor="middle" fill={AXIS_COLOR} fontWeight="600">
          {xLabel}
        </text>
        <text
          transform={`translate(13 ${MARGIN.top + plotH / 2}) rotate(-90)`}
          textAnchor="middle"
          fill={AXIS_COLOR}
          fontWeight="600"
        >
          {unit.length > maxUnitChars ? `${unit.slice(0, maxUnitChars - 1)}…` : unit}
        </text>

        {kind === 'bar'
          ? data.series.map((s, si) =>
              s.values.map((v, i) => {
                const x = cx(i) - barsW / 2 + si * barW;
                return (
                  <g key={`${s.name}-${i}`}>
                    <rect x={x} y={y(v)} width={barW - 1.5} height={y(0) - y(v)} fill={SERIES_COLORS[si % 4]} />
                    {showBarValues ? (
                      <text x={x + (barW - 1.5) / 2} y={y(v) - 4} textAnchor="middle" fontSize="11" fill={TEXT_COLOR}>
                        {formatNumber(v)}
                      </text>
                    ) : (
                      <text
                        transform={`translate(${x + (barW - 1.5) / 2 + 3.5} ${y(v) - 4}) rotate(-90)`}
                        fontSize="10"
                        fill={TEXT_COLOR}
                      >
                        {formatNumber(v)}
                      </text>
                    )}
                  </g>
                );
              }),
            )
          : data.series.map((s, si) => (
              <g key={s.name}>
                <polyline
                  fill="none"
                  stroke={SERIES_COLORS[si % 4]}
                  strokeWidth="2.2"
                  strokeLinejoin="round"
                  points={s.values.map((v, i) => `${cx(i)},${y(v)}`).join(' ')}
                />
                {s.values.map((v, i) => (
                  <path
                    key={i}
                    d={markerPath(MARKER_SHAPES[si % 4], cx(i), y(v), 4)}
                    fill="#fff"
                    stroke={SERIES_COLORS[si % 4]}
                    strokeWidth="2"
                  />
                ))}
              </g>
            ))}
      </svg>
    </div>
  );
};
