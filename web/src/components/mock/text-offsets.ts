/** DOM <-> character-offset helpers for an annotated text block. */

export type Anchor = { left: number; top: number; bottom: number };

function offsetOf(root: HTMLElement, node: Node, offset: number): number {
  const range = document.createRange();
  range.selectNodeContents(root);
  range.setEnd(node, offset);
  return range.toString().length;
}

/** Current native selection as trimmed [start, end) offsets, or null when it does not begin in this block. */
export function readSelection(
  root: HTMLElement,
  text: string,
): [number, number] | null {
  const sel = window.getSelection();
  if (!sel || !sel.rangeCount || sel.isCollapsed) return null;
  const range = sel.getRangeAt(0);
  if (!root.contains(range.startContainer)) return null;
  let start = offsetOf(root, range.startContainer, range.startOffset);
  // A selection that runs past the block (triple click) is clamped to its end.
  let end = root.contains(range.endContainer)
    ? offsetOf(root, range.endContainer, range.endOffset)
    : text.length;
  end = Math.min(end, text.length);
  while (start < end && /\s/.test(text[start])) start++;
  while (end > start && /\s/.test(text[end - 1])) end--;
  return end > start ? [start, end] : null;
}

/** Text node holding `offset`; at a node boundary a range start takes the next node so it does not land at the end of the previous (possibly previous-line) text. */
function locate(root: HTMLElement, offset: number, isStart = false): [Node, number] | null {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let seen = 0;
  let last: Text | null = null;
  for (let n = walker.nextNode() as Text | null; n; n = walker.nextNode() as Text | null) {
    last = n;
    if (isStart ? offset < seen + n.length : offset <= seen + n.length) return [n, offset - seen];
    seen += n.length;
  }
  return last ? [last, last.length] : null;
}

/** Viewport rect of [start, end) (first line only when it wraps), or null when it cannot be measured. */
export function anchorOf(
  root: HTMLElement | null,
  start: number,
  end: number,
): Anchor | null {
  if (!root) return null;
  const from = locate(root, start, true);
  const to = locate(root, end);
  if (!from || !to) return null;
  const range = document.createRange();
  range.setStart(from[0], from[1]);
  range.setEnd(to[0], to[1]);
  const rects = [...range.getClientRects()].filter((r) => r.width > 0);
  const first = rects[0] ?? range.getBoundingClientRect();
  const last = rects[rects.length - 1] ?? first;
  return { left: first.left, top: first.top, bottom: last.bottom };
}
