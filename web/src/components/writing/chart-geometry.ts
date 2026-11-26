import type { WritingChart } from '../../types/usecases';

/** Neutral-leaning palette that sits with the blush/lavender site theme; every series also has its own marker shape. */
export const SERIES_COLORS = ['#C73C78', '#7356B5', '#2F7F86', '#C7842B'] as const;
export const MARKER_SHAPES = ['circle', 'square', 'triangle', 'diamond'] as const;
export type MarkerShape = (typeof MARKER_SHAPES)[number];

export const AXIS_COLOR = '#8B6275';
export const GRID_COLOR = '#EADDE3';
export const TEXT_COLOR = '#3F2A35';

export interface ChartSeries {
  name: string;
  values: number[];
}

export interface ChartData {
  categories: string[];
  series: ChartSeries[];
}

/** Only a finite number, or a non-empty numeric string, counts as a value: null, "" and "  " never become 0. */
function toFiniteNumber(cell: unknown): number | null {
  if (typeof cell === 'number') return Number.isFinite(cell) ? cell : null;
  if (typeof cell !== 'string' || cell.trim() === '') return null;
  const n = Number(cell);
  return Number.isFinite(n) ? n : null;
}

/**
 * Reads a bank chart as categories (first column) x series (other columns).
 * Returns null when a value is not a finite number so the caller can fall back to the table.
 */
export function parseChart(chart: WritingChart): ChartData | null {
  if (chart.columns.length < 2 || chart.rows.length === 0) return null;
  const series: ChartSeries[] = chart.columns.slice(1).map((name) => ({ name, values: [] }));
  const categories: string[] = [];
  for (const row of chart.rows) {
    if (row.length < chart.columns.length) return null;
    categories.push(String(row[0]));
    for (let c = 0; c < series.length; c += 1) {
      const n = toFiniteNumber(row[c + 1]);
      if (n === null || n < 0) return null;
      series[c].values.push(n);
    }
  }
  return { categories, series };
}

/** Round axis maximum and tick values starting from zero (honest baseline for bars and lines alike). */
export function niceScale(maxValue: number, targetTicks = 5): { max: number; ticks: number[] } {
  const safeMax = maxValue > 0 ? maxValue : 1;
  const rough = safeMax / targetTicks;
  const mag = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= rough) ?? 10 * mag;
  const max = Math.ceil(safeMax / step) * step;
  const ticks: number[] = [];
  for (let v = 0; v <= max + step / 1e6; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  return { max, ticks };
}

export function formatNumber(n: number): string {
  return String(Math.round(n * 100) / 100);
}

/** Plain-text reading of a chart ("Series: category value, ...") for screen readers. */
export function describeChart(data: ChartData, unit: string): string {
  return data.series
    .map((s) => `${s.name}: ${data.categories.map((c, i) => `${c} ${formatNumber(s.values[i])}`).join(', ')}`)
    .join('. ')
    .concat(`. Đơn vị: ${unit}.`);
}

/** SVG path/points for a marker centred at (x, y). */
export function markerPath(shape: MarkerShape, x: number, y: number, r: number): string {
  switch (shape) {
    case 'square':
      return `M${x - r} ${y - r}h${2 * r}v${2 * r}h${-2 * r}z`;
    case 'triangle':
      return `M${x} ${y - r * 1.2}L${x + r * 1.1} ${y + r * 0.9}L${x - r * 1.1} ${y + r * 0.9}z`;
    case 'diamond':
      return `M${x} ${y - r * 1.25}L${x + r * 1.25} ${y}L${x} ${y + r * 1.25}L${x - r * 1.25} ${y}z`;
    default:
      return `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0z`;
  }
}
