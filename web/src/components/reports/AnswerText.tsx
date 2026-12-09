import React from 'react';

/** `**bold**` -> <strong>; everything else stays plain text (React escapes it, no HTML is injected). */
const inline = (text: string): React.ReactNode[] =>
  text.split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part));

const BULLET = /^\s*[-*•]\s+/;

/** The assistant's reply: paragraphs, "- " bullet lists and **bold**. Model text is untrusted, so no markdown library or raw HTML. */
export const AnswerText: React.FC<{ text: string }> = ({ text }) => {
  const blocks: { bullets: boolean; lines: string[] }[] = [];
  for (const line of text.split(/\r?\n/)) {
    if (!line.trim()) continue;
    const bullets = BULLET.test(line);
    const last = blocks[blocks.length - 1];
    if (last && last.bullets === bullets && bullets) last.lines.push(line.replace(BULLET, ''));
    else blocks.push({ bullets, lines: [bullets ? line.replace(BULLET, '') : line] });
  }
  return (
    <div className="space-y-2">
      {blocks.map((b, i) =>
        b.bullets ? (
          <ul key={i} className="list-disc space-y-1 pl-5">
            {b.lines.map((l, j) => <li key={j}>{inline(l)}</li>)}
          </ul>
        ) : (
          <p key={i}>{inline(b.lines[0])}</p>
        )
      )}
    </div>
  );
};
