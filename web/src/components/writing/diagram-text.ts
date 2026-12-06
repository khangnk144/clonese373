import type { WritingMapChart, WritingProcessChart } from '../../types/usecases';

/** Greedy word wrap by character count (SVG has no text wrapping); never returns an empty list. */
export function wrapText(text: string, maxChars: number): string[] {
  const lines: string[] = [];
  let line = '';
  for (const word of text.split(/\s+/).filter(Boolean)) {
    if (line && line.length + 1 + word.length > maxChars) {
      lines.push(line);
      line = word;
    } else {
      line = line ? `${line} ${word}` : word;
    }
  }
  if (line) lines.push(line);
  return lines.length ? lines : [''];
}

const kind = (type: string) => type.replace('_', ' ');

/** Plain-text equivalent of the process drawing for screen readers (stages in order, then the arrows). */
export function describeProcess(chart: WritingProcessChart): string {
  const label = new Map(chart.stages.map((s) => [s.id, s.label]));
  const groups = new Map(chart.groups.map((g) => [g.id, g.label]));
  const stages = chart.stages
    .map((s, i) => `${i + 1}. ${s.label}: ${s.caption}${s.group ? ` (${groups.get(s.group)})` : ''}`)
    .join('. ');
  const arrows = chart.edges.map((e) => `${label.get(e.from)} to ${label.get(e.to)}`).join('; ');
  const shape = chart.cycle ? 'a continuous cycle' : 'a sequence';
  return `${chart.title}: ${chart.stages.length} stages in ${shape}. ${stages}. Arrows: ${arrows}.`;
}

/** Compass region of a point on the canvas (north is up), as a screen-reader hint. */
function region(x: number, y: number, w: number, h: number): string {
  const col = x < w / 3 ? 'west' : x > (2 * w) / 3 ? 'east' : '';
  const row = y < h / 3 ? 'north' : y > (2 * h) / 3 ? 'south' : '';
  return [row, col].filter(Boolean).join('-') || 'centre';
}

/** Features and their rough position on one map; deliberately says nothing about changes between maps. */
export function describeMap(chart: WritingMapChart): string {
  const items = chart.features
    .map((f) => {
      const g = f.geometry;
      const pts = g.shape === 'rect' ? [[g.x + g.w / 2, g.y + g.h / 2]] : g.shape === 'circle' ? [[g.cx, g.cy]] : g.points;
      const [x, y] = g.shape === 'polyline' ? pts[Math.floor(pts.length / 2)] : pts.reduce(
        (a, p) => [a[0] + p[0] / pts.length, a[1] + p[1] / pts.length], [0, 0]);
      return `${f.label} (${kind(f.type)}, ${region(x, y, chart.width, chart.height)})`;
    })
    .join('; ');
  return `${chart.title}. North is at the top. Features: ${items}.`;
}
