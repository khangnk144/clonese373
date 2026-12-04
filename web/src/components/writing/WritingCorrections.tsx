import React from 'react';
import type { WritingCorrection } from '../../types/usecases';
import { CATEGORY_NAMES } from '../../services/writingLabels';

export const WritingCorrections: React.FC<{ corrections: WritingCorrection[] }> = ({ corrections }) => {
  if (corrections.length === 0) return null;
  return (
    <div className="space-y-3">
      <h3 className="font-display text-lg font-bold text-[#45303F]">Gợi ý chỉnh sửa</h3>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {corrections.map((c, i) => (
          <div key={i} className="p-4 rounded-2xl bg-white border border-[#F3E3E3] space-y-2 text-sm">
            <span className="inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FFF5F8] text-[#C73C78]">
              {CATEGORY_NAMES[c.category]}
            </span>
            <div className="space-y-1">
              <div className="line-through text-rose-800/80">{c.original}</div>
              <div className="font-bold text-emerald-800">→ {c.suggestion}</div>
            </div>
            <p className="text-xs text-[#75606F]">{c.reason}</p>
          </div>
        ))}
      </div>
    </div>
  );
};
