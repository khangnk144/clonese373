import type { GroupContext } from "./types";

export const BLANK = /_{3,}/;
const PLACEHOLDER = /\{([A-Za-z0-9_.-]+)\}/g;

/** "a {q1} b" -> ["a ", {id: "q1"}, " b"]. */
export function splitPlaceholders(text: string): (string | { id: string })[] {
  const out: (string | { id: string })[] = [];
  let last = 0;
  for (const m of text.matchAll(PLACEHOLDER)) {
    if (m.index > last) out.push(text.slice(last, m.index));
    out.push({ id: m[1] });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function groupIndexes(ctx: GroupContext): number[] {
  const { first, last } = ctx.group;
  return Array.from({ length: last - first + 1 }, (_, k) => first + k);
}

/** "Questions 5–7", or "Question 5" for a single one. */
export function rangeLabel(first: number, last: number): string {
  return first === last
    ? `Question ${first + 1}`
    : `Questions ${first + 1}–${last + 1}`;
}
