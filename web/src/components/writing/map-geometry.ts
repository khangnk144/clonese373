import type { WritingMapFeature, WritingMapFeatureType } from '../../types/usecases';

export const LINE_TYPES: ReadonlySet<WritingMapFeatureType> = new Set(['road', 'path', 'railway', 'river']);

/** Paint order: ground cover first, then water/roads, then bridges and buildings on top. */
const LAYER: Record<WritingMapFeatureType, number> = {
  sea: 0, lake: 0, beach: 0, park: 0, field: 0, area: 0, trees: 1, car_park: 1,
  river: 2, railway: 3, road: 3, path: 3, bridge: 4, building: 5, house: 5,
};

export const byLayer = (features: WritingMapFeature[]): WritingMapFeature[] =>
  features.map((f, i) => ({ f, i })).sort((a, b) => LAYER[a.f.type] - LAYER[b.f.type] || a.i - b.i).map((x) => x.f);

export const TYPE_NAMES: Record<WritingMapFeatureType, string> = {
  building: 'Building', house: 'Building', road: 'Road', path: 'Path', railway: 'Railway', river: 'River',
  bridge: 'Bridge', sea: 'Sea', lake: 'Lake', beach: 'Beach', park: 'Park', trees: 'Trees',
  car_park: 'Car park', field: 'Field', area: 'Area',
};

/** Legend rows: one per visible type (house shares the building row), in a stable reading order. */
export function legendTypes(features: WritingMapFeature[]): WritingMapFeatureType[] {
  const present = new Set<WritingMapFeatureType>(features.map((f) => (f.type === 'house' ? 'building' : f.type)));
  return (Object.keys(LAYER) as WritingMapFeatureType[]).filter((t) => present.has(t) && t !== 'house');
}

export function extent(f: WritingMapFeature): [number, number, number, number] {
  const g = f.geometry;
  if (g.shape === 'rect') return [g.x, g.y, g.x + g.w, g.y + g.h];
  if (g.shape === 'circle') return [g.cx - g.r, g.cy - g.r, g.cx + g.r, g.cy + g.r];
  const xs = g.points.map((p) => p[0]);
  const ys = g.points.map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

/** Point along a polyline at half its length. */
function polylineMidpoint(points: [number, number][]): [number, number] {
  const lengths = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
  let left = lengths.reduce((a, b) => a + b, 0) / 2;
  for (let i = 0; i < lengths.length; i += 1) {
    if (left <= lengths[i] || i === lengths.length - 1) {
      const t = lengths[i] ? Math.min(left / lengths[i], 1) : 0;
      return [points[i][0] + (points[i + 1][0] - points[i][0]) * t, points[i][1] + (points[i + 1][1] - points[i][1]) * t];
    }
    left -= lengths[i];
  }
  return points[0];
}

/** Where the label sits: the explicit label_at, the middle of a line, or the middle of the shape's extent. */
export function labelPoint(f: WritingMapFeature): [number, number] {
  if (f.label_at) return f.label_at;
  if (f.geometry.shape === 'polyline') return polylineMidpoint(f.geometry.points);
  const [x0, y0, x1, y1] = extent(f);
  return [(x0 + x1) / 2, (y0 + y1) / 2];
}

export function shapePath(f: WritingMapFeature): string {
  const g = f.geometry;
  if (g.shape === 'polyline' || g.shape === 'polygon') {
    return g.points.map((p, i) => `${i ? 'L' : 'M'}${p[0]} ${p[1]}`).join('') + (g.shape === 'polygon' ? 'Z' : '');
  }
  return '';
}
