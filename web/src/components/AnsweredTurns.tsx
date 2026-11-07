import React from 'react';
import { Lock } from 'lucide-react';
import type { AnswerView } from '../types';

/** Read-only history. Candidate text is untrusted: rendered as plain text only. */
export const AnsweredTurns: React.FC<{ answers: AnswerView[] }> = ({ answers }) => {
  if (answers.length === 0) return null;
  return (
    <div className="space-y-3">
      {answers.map((a) => (
        <div
          key={a.turn_id}
          className="stationery-card-soft rounded-2xl p-4 border border-[#FFE0EC] space-y-2"
        >
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-[#FFEBF3] text-[#E04A86] border border-[#FFCCD9]">
              Part {a.part} · Lượt {a.turn_id}
            </span>
            <span className="text-[10px] text-[#8B6275] flex items-center gap-1">
              <Lock className="w-3 h-3" /> Đã gửi
            </span>
          </div>
          <p className="text-xs sm:text-sm font-semibold text-[#5B2B3F] whitespace-pre-line">🎀 {a.question}</p>
          <p className="text-xs sm:text-sm text-[#5B2B3F] bg-white border border-[#FFE6F0] rounded-xl p-3 whitespace-pre-wrap break-words">
            {a.text}
          </p>
        </div>
      ))}
    </div>
  );
};
