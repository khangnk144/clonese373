import React from 'react';
import { MARKER_SHAPES, SERIES_COLORS, markerPath } from './chart-geometry';

/** Legend swatch repeats the marker shape so series are not told apart by colour alone. */
export const WritingChartLegend: React.FC<{ names: string[]; withMarkers: boolean }> = ({ names, withMarkers }) => (
  <ul className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs text-[#3F2A35]">
    {names.map((name, i) => (
      <li key={name} className="flex items-center gap-1.5">
        <svg width="18" height="12" aria-hidden="true">
          {withMarkers ? (
            <>
              <line x1="0" x2="18" y1="6" y2="6" stroke={SERIES_COLORS[i % 4]} strokeWidth="2" />
              <path d={markerPath(MARKER_SHAPES[i % 4], 9, 6, 3.5)} fill="#fff" stroke={SERIES_COLORS[i % 4]} strokeWidth="1.8" />
            </>
          ) : (
            <rect x="2" y="1" width="14" height="10" fill={SERIES_COLORS[i % 4]} />
          )}
        </svg>
        {name}
      </li>
    ))}
  </ul>
);
