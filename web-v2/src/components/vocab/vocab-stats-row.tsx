import React from 'react';
import type { SrsStats } from '@legacy/types';

export const VocabStatsRow: React.FC<{ stats: SrsStats | null }> = ({ stats }) => {
  if (!stats) return null;
  const items: [string, number][] = [
    ['Đến hạn', stats.due],
    ['Tổng thẻ', stats.total],
    ['Thẻ mới', stats.new],
    ['Đã thuộc', stats.mature],
  ];
  return (
    <dl className="grid grid-cols-2 sm:grid-cols-4 divide-x divide-line rounded-2xl border border-line bg-surface py-3 text-center">
      {items.map(([label, value]) => (
        <div key={label} className="px-2">
          <dd className="text-xl font-semibold tabular-nums text-ink">{value}</dd>
          <dt className="text-xs text-ink-soft">{label}</dt>
        </div>
      ))}
    </dl>
  );
};
