import React, { useMemo } from 'react';
import type { WritingEvidence } from '../../types/usecases';
import { evidenceSegments } from '../../services/evidenceSegments';

/** Shows the STORED essay (not the textarea) with the active criterion's quotes highlighted. */
export const WritingEssayView: React.FC<{ essay: string; evidence: WritingEvidence[] }> = ({ essay, evidence }) => {
  const segments = useMemo(() => evidenceSegments(essay, evidence), [essay, evidence]);
  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-[#45303F] p-4 rounded-2xl bg-[#FFFCFA] border border-[#F3E3E3]">
      {segments.map((s, i) =>
        s.highlighted ? (
          <mark key={i} className="bg-[#FDE6EE] text-[#45303F] rounded px-0.5">
            {s.text}
          </mark>
        ) : (
          <React.Fragment key={i}>{s.text}</React.Fragment>
        )
      )}
    </p>
  );
};
