import React, { useMemo } from 'react';
import type { WritingEvidence } from '../../types/usecases';
import { evidenceSegments } from '../../services/evidenceSegments';

/** Shows the STORED essay (not the textarea) with the active criterion's quotes highlighted. */
export const WritingEssayView: React.FC<{ essay: string; evidence: WritingEvidence[] }> = ({ essay, evidence }) => {
  const segments = useMemo(() => evidenceSegments(essay, evidence), [essay, evidence]);
  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-[#5B2B3F] p-4 rounded-2xl bg-[#FFFDFE] border border-[#FFE0EC]">
      {segments.map((s, i) =>
        s.highlighted ? (
          <mark key={i} className="bg-[#FFD6E7] text-[#5B2B3F] rounded px-0.5">
            {s.text}
          </mark>
        ) : (
          <React.Fragment key={i}>{s.text}</React.Fragment>
        )
      )}
    </p>
  );
};
