import React from 'react';
import { Frown, Meh, Smile } from 'lucide-react';
import type { SrsReviewResult } from '@legacy/types';

const VERDICT = {
  correct: { text: 'Chính xác', Icon: Smile, cls: 'bg-emerald-100 text-emerald-800' },
  minor_typo: { text: 'Gần đúng', Icon: Meh, cls: 'bg-amber-100 text-amber-800' },
  wrong: { text: 'Chưa đúng', Icon: Frown, cls: 'bg-red-50 text-red-800' },
} as const;

export const VerdictChip: React.FC<{ label: SrsReviewResult['label'] }> = ({ label }) => {
  const { text, Icon, cls } = VERDICT[label];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ${cls}`}>
      <Icon className="h-4 w-4" aria-hidden="true" />
      {text}
    </span>
  );
};
