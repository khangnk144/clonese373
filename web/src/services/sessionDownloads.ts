import type { SessionView } from '../types';

function downloadBlob(filename: string, content: string, mime: string): void {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Assessment exactly as returned by the server. */
export function downloadResultJson(session: SessionView): void {
  if (!session.assessment) return;
  downloadBlob(
    `${session.code}-ket-qua.json`,
    JSON.stringify(session.assessment, null, 2),
    'application/json'
  );
}

export function downloadTranscriptTxt(session: SessionView): void {
  const lines: string[] = [`Phiên ${session.code} - ${session.topic}`, ''];
  for (const a of session.answers) {
    lines.push(`[Part ${a.part} - Turn ${a.turn_id}] Examiner: ${a.question}`);
    lines.push(`Candidate: ${a.text}`, '');
  }
  downloadBlob(`${session.code}-transcript.txt`, lines.join('\n'), 'text/plain');
}

export const countWords = (s: string): number => s.trim().split(/\s+/).filter(Boolean).length;

export function formatClock(totalSec: number): string {
  const s = Math.max(0, Math.floor(totalSec));
  const mm = String(Math.floor(s / 60)).padStart(2, '0');
  return `${mm}:${String(s % 60).padStart(2, '0')}`;
}

export const MODE_LABELS: Record<string, string> = {
  full: 'Full Test (Part 1 - 2 - 3)',
  part1: 'Part 1 (Giới thiệu & Làm quen)',
  part2: 'Part 2 (Nói độc thoại · Cue card)',
  part3: 'Part 3 (Thảo luận mở rộng & Đào sâu)',
};

/** Clipboard may be missing (insecure context) or denied; never throws. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard?.writeText(text);
    return !!navigator.clipboard;
  } catch {
    return false;
  }
}
