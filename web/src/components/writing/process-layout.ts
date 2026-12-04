import type { WritingProcessChart } from '../../types/usecases';
import { wrapText } from './diagram-text';

export const BOX_W = 150;
const LABEL_CHARS = 19;
const CAPTION_CHARS = 25;
export const LABEL_LINE = 16;
export const CAPTION_LINE = 13.5;
const PAD = 14;
const GAP_X = 44;
const GAP_Y = 52;
const MARGIN = 14;

export interface StageBox {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
  label: string[];
  caption: string[];
  /** Baselines of the first label / caption line, centred as one text block inside the box. */
  labelY: number;
  captionY: number;
  group: number; // index into chart.groups, -1 when ungrouped
  badge: number | null; // step number shown on flow diagrams
}

export interface ProcessLayout {
  width: number;
  height: number;
  boxes: StageBox[];
  arrows: { x1: number; y1: number; x2: number; y2: number }[];
}

/** Point where the ray from a box centre towards (tx, ty) leaves the box, pushed `gap` further out. */
function edgePoint(b: StageBox, tx: number, ty: number, gap: number): [number, number] {
  const cx = b.x + b.w / 2;
  const cy = b.y + b.h / 2;
  const dx = tx - cx;
  const dy = ty - cy;
  const len = Math.hypot(dx, dy) || 1;
  const t = Math.min(dx ? b.w / 2 / Math.abs(dx) : Infinity, dy ? b.h / 2 / Math.abs(dy) : Infinity);
  return [cx + dx * t + (dx / len) * gap, cy + dy * t + (dy / len) * gap];
}

/** Cycle: boxes on an ellipse starting at 12 o'clock and running clockwise. Flow: boxes on the col/row grid. */
export function layoutProcess(chart: WritingProcessChart): ProcessLayout {
  const wrapped = chart.stages.map((s) => ({ label: wrapText(s.label, LABEL_CHARS), caption: wrapText(s.caption, CAPTION_CHARS) }));
  const h = Math.max(...wrapped.map((w) => w.label.length * LABEL_LINE + w.caption.length * CAPTION_LINE)) + 2 * PAD - 2;
  const groupIndex = (id?: string | null) => chart.groups.findIndex((g) => g.id === id);
  const boxes: StageBox[] = chart.stages.map((s, i) => ({
    id: s.id, x: 0, y: 0, w: BOX_W, h, ...wrapped[i], labelY: 0, captionY: 0, group: groupIndex(s.group),
    badge: chart.cycle ? null : i + 1,
  }));

  let width: number;
  let height: number;
  if (chart.cycle) {
    const n = boxes.length;
    const rx = Math.max(BOX_W / 2 + 70, n * 42);
    const ry = Math.max(h / 2 + 60, n * 24);
    width = 2 * rx + BOX_W + 2 * MARGIN;
    height = 2 * ry + h + 2 * MARGIN;
    boxes.forEach((b, i) => {
      const a = -Math.PI / 2 + (2 * Math.PI * i) / n;
      b.x = width / 2 + rx * Math.cos(a) - b.w / 2;
      b.y = height / 2 + ry * Math.sin(a) - b.h / 2;
    });
  } else {
    const cells = chart.stages.map((s) => [s.col ?? 0, s.row ?? 0]);
    const cols = Math.max(...cells.map((c) => c[0])) + 1;
    const rows = Math.max(...cells.map((c) => c[1])) + 1;
    width = cols * BOX_W + (cols - 1) * GAP_X + 2 * MARGIN;
    height = rows * h + (rows - 1) * GAP_Y + 2 * MARGIN;
    boxes.forEach((b, i) => {
      b.x = MARGIN + cells[i][0] * (BOX_W + GAP_X);
      b.y = MARGIN + cells[i][1] * (h + GAP_Y);
    });
  }

  for (const b of boxes) {
    const top = b.y + (b.h - b.label.length * LABEL_LINE - b.caption.length * CAPTION_LINE) / 2;
    b.labelY = top + 12;
    b.captionY = top + b.label.length * LABEL_LINE + 10;
  }

  const byId = new Map(boxes.map((b) => [b.id, b]));
  const arrows = chart.edges.map((e) => {
    const from = byId.get(e.from)!;
    const to = byId.get(e.to)!;
    const [x1, y1] = edgePoint(from, to.x + to.w / 2, to.y + to.h / 2, 3);
    const [x2, y2] = edgePoint(to, from.x + from.w / 2, from.y + from.h / 2, 4);
    return { x1, y1, x2, y2 };
  });
  return { width, height, boxes, arrows };
}
