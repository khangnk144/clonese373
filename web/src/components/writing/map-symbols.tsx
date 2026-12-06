import React from 'react';
import type { WritingMapFeature, WritingMapFeatureType } from '../../types/usecases';
import { shapePath } from './map-geometry';

export const INK = '#262626';

/** Fill for each area type (a pattern id suffix, resolved per diagram instance by `fillFor`). */
const AREA_STYLE: Partial<Record<WritingMapFeatureType, { fill: string; stroke: string; dash?: string }>> = {
  sea: { fill: 'water', stroke: '#8FA9B8' },
  lake: { fill: 'water', stroke: '#8FA9B8' },
  beach: { fill: 'sand', stroke: '#B9AB86' },
  park: { fill: 'grass', stroke: '#8DA07F' },
  field: { fill: 'grass', stroke: '#8DA07F' },
  trees: { fill: 'trees', stroke: '#5E7155' },
  area: { fill: 'plain', stroke: '#6B6B6B', dash: '5 4' },
  car_park: { fill: 'plain', stroke: '#4A4A4A' },
  bridge: { fill: 'planks', stroke: INK },
  building: { fill: 'white', stroke: INK },
  house: { fill: 'white', stroke: INK },
};

const SOLID: Record<string, string> = { white: '#FFFFFF', plain: '#ECECEC' };

export const fillFor = (uid: string, key: string): string => (SOLID[key] ? SOLID[key] : `url(#${uid}-${key})`);

/** Tiled fills (water waves, sand dots, grass ticks, tree crowns, bridge planks). */
export const MapDefs: React.FC<{ uid: string }> = ({ uid }) => (
  <defs>
    <pattern id={`${uid}-water`} width="22" height="12" patternUnits="userSpaceOnUse">
      <rect width="22" height="12" fill="#DCE8EF" />
      <path d="M0 6q5.5-5 11 0t11 0" fill="none" stroke="#9DB5C3" strokeWidth="1.1" />
    </pattern>
    <pattern id={`${uid}-sand`} width="12" height="12" patternUnits="userSpaceOnUse">
      <rect width="12" height="12" fill="#F4EFE2" />
      <circle cx="3" cy="3" r="1" fill="#CDBF9C" />
      <circle cx="9" cy="9" r="1" fill="#CDBF9C" />
    </pattern>
    <pattern id={`${uid}-grass`} width="14" height="14" patternUnits="userSpaceOnUse">
      <rect width="14" height="14" fill="#EEF3EA" />
      <path d="M3 5v-3M2 5l1-2M4 5l-1-2M10 12v-3M9 12l1-2M11 12l-1-2" stroke="#9DB08F" strokeWidth="1" fill="none" />
    </pattern>
    <pattern id={`${uid}-trees`} width="20" height="20" patternUnits="userSpaceOnUse">
      <rect width="20" height="20" fill="#E6EDE1" />
      <circle cx="6" cy="6" r="4.2" fill="#CFDCC8" stroke="#5E7155" strokeWidth="1" />
      <circle cx="15" cy="15" r="4.2" fill="#CFDCC8" stroke="#5E7155" strokeWidth="1" />
    </pattern>
    <pattern id={`${uid}-planks`} width="6" height="6" patternUnits="userSpaceOnUse">
      <rect width="6" height="6" fill="#FFFFFF" />
      <path d="M0 0h6" stroke="#262626" strokeWidth="1.2" />
    </pattern>
  </defs>
);

const LINE_LAYERS: Record<string, { color: string; width: number; dash?: string }[]> = {
  river: [{ color: '#8FA9B8', width: 18 }, { color: '#DCE8EF', width: 14 }],
  road: [{ color: '#333333', width: 16 }, { color: '#D6D6D6', width: 12 }],
  railway: [{ color: INK, width: 2.6 }, { color: INK, width: 9, dash: '2 9' }],
  path: [{ color: '#3F3F3F', width: 2.6, dash: '7 5' }],
};

/** One feature's drawing (no label): areas as filled shapes, lines as stacked strokes. */
export const MapFeatureShape: React.FC<{ feature: WritingMapFeature; uid: string }> = ({ feature, uid }) => {
  const g = feature.geometry;
  if (g.shape === 'polyline') {
    const d = shapePath(feature);
    return (
      <g>
        {(LINE_LAYERS[feature.type] ?? []).map((l, i) => (
          <path key={i} d={d} fill="none" stroke={l.color} strokeWidth={l.width} strokeDasharray={l.dash} strokeLinejoin="round" />
        ))}
      </g>
    );
  }
  const style = AREA_STYLE[feature.type] ?? { fill: 'plain', stroke: '#6B6B6B' };
  const common = {
    fill: fillFor(uid, style.fill),
    stroke: style.stroke,
    strokeWidth: feature.type === 'building' || feature.type === 'house' || feature.type === 'bridge' ? 2 : 1.3,
    strokeDasharray: style.dash,
  };
  if (g.shape === 'rect') {
    return (
      <g>
        <rect x={g.x} y={g.y} width={g.w} height={g.h} rx={feature.type === 'building' ? 2 : 0} {...common} />
        {feature.type === 'car_park' && (
          <g>
            <rect x={g.x + 6} y={g.y + 6} width="16" height="16" rx="3" fill="#262626" />
            <text x={g.x + 14} y={g.y + 18.5} textAnchor="middle" fontSize="12" fontWeight="700" fill="#fff">P</text>
          </g>
        )}
      </g>
    );
  }
  if (g.shape === 'circle') return <circle cx={g.cx} cy={g.cy} r={g.r} {...common} />;
  return <path d={shapePath(feature)} {...common} />;
};

/** Legend swatch for one feature type, drawn from the same fills as the map. */
export const LegendSwatch: React.FC<{ type: WritingMapFeatureType; uid: string }> = ({ type, uid }) => {
  const lines = LINE_LAYERS[type];
  return (
    <svg width="26" height="14" aria-hidden="true">
      {lines ? (
        lines.map((l, i) => (
          <line key={i} x1="1" x2="25" y1="7" y2="7" stroke={l.color} strokeWidth={Math.min(l.width, 10)} strokeDasharray={l.dash} />
        ))
      ) : (
        <rect
          x="1" y="1" width="24" height="12"
          fill={fillFor(uid, (AREA_STYLE[type] ?? { fill: 'plain' }).fill)}
          stroke={(AREA_STYLE[type] ?? { stroke: '#6B6B6B' }).stroke}
          strokeWidth="1.2"
          strokeDasharray={AREA_STYLE[type]?.dash}
        />
      )}
    </svg>
  );
};
