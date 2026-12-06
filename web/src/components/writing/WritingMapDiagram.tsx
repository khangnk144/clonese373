import React, { useId } from 'react';
import type { WritingMapChart, WritingMapFeature } from '../../types/usecases';
import { TEXT_COLOR } from './chart-geometry';
import { wrapText } from './diagram-text';
import { TYPE_NAMES, byLayer, extent, labelPoint, legendTypes } from './map-geometry';
import { INK, LegendSwatch, MapDefs, MapFeatureShape } from './map-symbols';

const FONT = 14;
const CHAR_W = FONT * 0.56;
const MIN_WIDTH = 480; // narrower screens scroll sideways instead of shrinking the labels

/** Building labels sit inside the box; every other label gets a small white plate so it stays readable. */
const FeatureLabel: React.FC<{ feature: WritingMapFeature }> = ({ feature }) => {
  const [x, y] = labelPoint(feature);
  const inside = feature.geometry.shape === 'rect' && (feature.type === 'building' || feature.type === 'house');
  let lines = [feature.label];
  if (inside && feature.geometry.shape === 'rect') {
    lines = wrapText(feature.label, Math.max(6, Math.floor((feature.geometry.w - 10) / CHAR_W)));
  } else {
    const [x0, , x1] = extent(feature);
    if (feature.geometry.shape !== 'polyline' && feature.label.length * CHAR_W > x1 - x0 - 8) {
      lines = wrapText(feature.label, Math.max(8, Math.floor((x1 - x0 - 12) / CHAR_W)));
    }
  }
  const width = Math.max(...lines.map((l) => l.length)) * CHAR_W + 10;
  const height = lines.length * (FONT + 2) + 4;
  return (
    <g>
      {!inside && (
        <rect x={x - width / 2} y={y - height / 2} width={width} height={height} rx="3" fill="#FFFFFF" fillOpacity="0.93" stroke="#8A8A8A" strokeWidth="0.8" />
      )}
      <text textAnchor="middle" fontSize={FONT} fontWeight="600" fill={INK}>
        {lines.map((line, i) => (
          <tspan key={i} x={x} y={y - ((lines.length - 1) * (FONT + 2)) / 2 + i * (FONT + 2) + FONT * 0.36}>{line}</tspan>
        ))}
      </text>
    </g>
  );
};

const Compass: React.FC<{ x: number; y: number }> = ({ x, y }) => (
  <g aria-hidden="true" transform={`translate(${x} ${y})`}>
    <circle r="27" cy="-2" fill="#fff" fillOpacity="0.9" stroke="#8A8A8A" strokeWidth="0.8" />
    <text y="-13" textAnchor="middle" fontSize="13" fontWeight="700" fill={INK}>N</text>
    <path d="M0 -8L8 17L0 11L-8 17Z" fill={INK} />
  </g>
);

const ScaleBar: React.FC<{ x: number; y: number; length: number; metres: number }> = ({ x, y, length, metres }) => (
  <g aria-hidden="true" transform={`translate(${x} ${y})`}>
    <rect x="-6" y="-19" width={length + 12} height="30" rx="3" fill="#fff" fillOpacity="0.9" />
    <path d={`M0 -4V4M0 0H${length}M${length} -4V4`} stroke={INK} strokeWidth="2" fill="none" />
    <text x={length / 2} y="-8" textAnchor="middle" fontSize="12" fill={INK}>{metres} m</text>
  </g>
);

/** Exam-style map: ground cover, water, roads and buildings from the stored geometry, with compass and legend. */
export const WritingMapDiagram: React.FC<{
  chart: WritingMapChart;
  ariaLabel: string;
  describedBy: string;
}> = ({ chart, ariaLabel, describedBy }) => {
  const uid = `map${useId().replace(/:/g, '')}`;
  const ordered = byLayer(chart.features);
  return (
    <div className="space-y-2">
      <div className="overflow-x-auto">
        <svg
          viewBox={`0 0 ${chart.width} ${chart.height}`}
          role="img"
          aria-label={ariaLabel}
          aria-describedby={describedBy}
          className="block mx-auto w-full"
          style={{ minWidth: Math.min(chart.width, MIN_WIDTH), maxWidth: chart.width }}
          fontFamily="Arial, Helvetica, sans-serif"
        >
          <MapDefs uid={uid} />
          <rect width={chart.width} height={chart.height} fill="#FFFFFF" />
          {ordered.map((f) => <MapFeatureShape key={f.id} feature={f} uid={uid} />)}
          {ordered.map((f) => <FeatureLabel key={`l-${f.id}`} feature={f} />)}
          <rect x="0.75" y="0.75" width={chart.width - 1.5} height={chart.height - 1.5} fill="none" stroke={INK} strokeWidth="1.5" />
          <Compass x={chart.width - 36} y={40} />
          {chart.scale && <ScaleBar x={20} y={chart.height - 16} length={chart.scale.length} metres={chart.scale.metres} />}
        </svg>
      </div>
      <ul className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs" style={{ color: TEXT_COLOR }}>
        {legendTypes(chart.features).map((t) => (
          <li key={t} className="flex items-center gap-1.5">
            <LegendSwatch type={t} uid={uid} />
            {TYPE_NAMES[t]}
          </li>
        ))}
      </ul>
    </div>
  );
};
