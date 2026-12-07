/** Pure range logic for exam highlights. Offsets are character offsets into the text of one block (`target`). */
export type Mark = { target: string; start: number; end: number; note: string };

/** Mirrors the backend limits in agent/mock_exam.py. */
export const MAX_NOTE = 2000;
export const MAX_MARKS = 500;

const sameBlock = (m: Mark, target: string) => m.target === target;
/** Overlapping or directly adjacent: these merge into one mark when highlighting. */
const touches = (m: Mark, start: number, end: number) =>
  m.start <= end && m.end >= start;
/** Strict overlap of at least one character. */
const overlaps = (m: Mark, start: number, end: number) =>
  m.start < end && m.end > start;

const cleanNote = (note: string) => note.trim().slice(0, MAX_NOTE);

/** Distinct non-empty notes, in text order, one per line. */
export function joinNotes(list: Mark[]): string {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const m of [...list].sort((a, b) => a.start - b.start)) {
    const note = m.note.trim();
    if (note && !seen.has(note)) {
      seen.add(note);
      out.push(note);
    }
  }
  return out.join("\n").slice(0, MAX_NOTE);
}

function merge(marks: Mark[], target: string, start: number, end: number) {
  const hit = marks.filter((m) => sameBlock(m, target) && touches(m, start, end));
  const rest = marks.filter((m) => !(sameBlock(m, target) && touches(m, start, end)));
  const merged: Mark = {
    target,
    start: Math.min(start, ...hit.map((m) => m.start)),
    end: Math.max(end, ...hit.map((m) => m.end)),
    note: joinNotes(hit),
  };
  return { rest, merged };
}

/** Highlight [start, end): union with every mark it touches; their notes are kept. */
export function addHighlight(
  marks: Mark[],
  target: string,
  start: number,
  end: number,
): Mark[] {
  if (end <= start) return marks;
  const { rest, merged } = merge(marks, target, start, end);
  return [...rest, merged];
}

/** Set the note of the range. An exact existing mark is edited in place; otherwise the range is highlighted (merged) first. An empty note keeps the highlight. */
export function setNote(
  marks: Mark[],
  target: string,
  start: number,
  end: number,
  note: string,
): Mark[] {
  if (end <= start) return marks;
  const value = cleanNote(note);
  if (marks.some((m) => sameBlock(m, target) && m.start === start && m.end === end))
    return marks.map((m) =>
      sameBlock(m, target) && m.start === start && m.end === end
        ? { ...m, note: value }
        : m,
    );
  const { rest, merged } = merge(marks, target, start, end);
  return [...rest, { ...merged, note: value }];
}

/** Marks of the block sharing at least one character with the range. */
export function marksIn(
  marks: Mark[],
  target: string,
  start: number,
  end: number,
): Mark[] {
  return marks.filter((m) => sameBlock(m, target) && overlaps(m, start, end));
}

/** Un-highlight [start, end): overlapped marks lose only those characters; the remaining piece(s) keep the note. */
export function clearRange(
  marks: Mark[],
  target: string,
  start: number,
  end: number,
): Mark[] {
  const out: Mark[] = [];
  for (const m of marks) {
    if (!(sameBlock(m, target) && overlaps(m, start, end))) {
      out.push(m);
      continue;
    }
    if (m.start < start) out.push({ ...m, end: start });
    if (m.end > end) out.push({ ...m, start: end });
  }
  return out;
}

export const clearAll = (marks: Mark[], target: string): Mark[] =>
  marks.filter((m) => !sameBlock(m, target));

/** Note to prefill the editor with: the exact mark's note, else the notes that would merge. */
export function noteFor(
  marks: Mark[],
  target: string,
  start: number,
  end: number,
): string {
  const exact = marks.find(
    (m) => sameBlock(m, target) && m.start === start && m.end === end,
  );
  if (exact) return exact.note;
  return joinNotes(
    marks.filter((m) => sameBlock(m, target) && touches(m, start, end)),
  );
}

/** Sorted, clamped, non-overlapping marks of the block, safe to slice the text with. */
export function normalizeBlock(
  marks: Mark[],
  target: string,
  length: number,
): Mark[] {
  const out: Mark[] = [];
  const sorted = marks
    .filter((m) => sameBlock(m, target))
    .map((m) => ({ ...m, start: Math.max(0, m.start), end: Math.min(length, m.end) }))
    .filter((m) => m.end > m.start)
    .sort((a, b) => a.start - b.start);
  for (const m of sorted) {
    const prev = out[out.length - 1];
    if (!prev || m.start >= prev.end) out.push(m);
    else if (m.end > prev.end) out[out.length - 1] = { ...prev, end: m.end, note: joinNotes([prev, m]) };
  }
  return out;
}
