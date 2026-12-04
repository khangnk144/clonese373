import React from 'react';
import { Lock } from 'lucide-react';
import type { AnswerView } from '../types';

/** Read-only history. Candidate text is untrusted: rendered as plain text only. */
export const AnsweredTurns: React.FC<{ answers: AnswerView[] }> = ({ answers }) => {
  if (answers.length === 0) return null;
  return (
    <div className="space-y-3">
      {answers.map((a) => (
        <div key={a.turn_id} className="rounded-2xl p-4 border border-[#F3E3E3] bg-white space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-[#FFF5F8] text-[#C73C78] tabular-nums">
              Part {a.part} · Lượt {a.turn_id}
            </span>
            <span className="text-xs text-[#75606F] flex items-center gap-1">
              <Lock className="w-3 h-3" aria-hidden="true" /> Đã gửi
            </span>
          </div>
          <p className="text-sm font-semibold text-[#45303F] whitespace-pre-line">{a.question}</p>
          <p className="text-sm text-[#45303F] bg-[#FFFCFA] border border-[#F3E3E3] rounded-xl p-3 whitespace-pre-wrap break-words">
            {a.text}
          </p>
        </div>
      ))}
    </div>
  );
};
