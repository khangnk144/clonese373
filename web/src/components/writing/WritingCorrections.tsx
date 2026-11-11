import React from 'react';
import { Sparkles } from 'lucide-react';
import type { WritingCorrection } from '../../types/usecases';
import { CATEGORY_NAMES } from '../../services/writingLabels';

export const WritingCorrections: React.FC<{ corrections: WritingCorrection[] }> = ({ corrections }) => {
  if (corrections.length === 0) return null;
  return (
    <div className="space-y-3">
      <h3 className="font-extrabold text-sm text-[#5B2B3F] flex items-center gap-1.5">
        <Sparkles className="w-4 h-4 text-[#FF6FA5]" /> Gợi ý chỉnh sửa
      </h3>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {corrections.map((c, i) => (
          <div key={i} className="p-4 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC] space-y-2 text-xs">
            <span className="inline-block px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-white border border-[#FFCCD9] text-[#E04A86]">
              {CATEGORY_NAMES[c.category]}
            </span>
            <div className="space-y-1">
              <div className="line-through text-rose-800/80">{c.original}</div>
              <div className="font-bold text-emerald-800">→ {c.suggestion}</div>
            </div>
            <p className="text-[11px] text-[#8B6275]">{c.reason}</p>
          </div>
        ))}
      </div>
    </div>
  );
};
