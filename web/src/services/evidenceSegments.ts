export interface EvidenceRange {
  quote: string;
  start_char: number;
  end_char: number;
}

export interface EssaySegment {
  text: string;
  highlighted: boolean;
}

/**
 * Splits the STORED essay into plain / highlighted segments.
 *
 * Offsets from the server are Python str indexes, i.e. Unicode CODE POINTS. A JS string is
 * UTF-16, so essay.slice(start, end) drifts by one for every character outside the BMP
 * (emoji, some CJK) that appears before the quote. Array.from(essay) iterates by code point,
 * so indexing that array matches the server's offsets.
 *
 * A range whose slice does not equal its quote is dropped instead of highlighting wrong text.
 * Overlapping or touching ranges are merged.
 */
export function evidenceSegments(essay: string, ranges: EvidenceRange[]): EssaySegment[] {
  const points = Array.from(essay);
  const valid = ranges
    .filter(
      (r) =>
        Number.isInteger(r.start_char) &&
        Number.isInteger(r.end_char) &&
        r.start_char >= 0 &&
        r.end_char > r.start_char &&
        r.end_char <= points.length &&
        points.slice(r.start_char, r.end_char).join('') === r.quote
    )
    .map((r) => [r.start_char, r.end_char] as [number, number])
    .sort((a, b) => a[0] - b[0]);

  const merged: [number, number][] = [];
  for (const [start, end] of valid) {
    const last = merged[merged.length - 1];
    if (last && start <= last[1]) last[1] = Math.max(last[1], end);
    else merged.push([start, end]);
  }

  const segments: EssaySegment[] = [];
  let cursor = 0;
  for (const [start, end] of merged) {
    if (start > cursor) segments.push({ text: points.slice(cursor, start).join(''), highlighted: false });
    segments.push({ text: points.slice(start, end).join(''), highlighted: true });
    cursor = end;
  }
  if (cursor < points.length) segments.push({ text: points.slice(cursor).join(''), highlighted: false });
  return segments;
}
