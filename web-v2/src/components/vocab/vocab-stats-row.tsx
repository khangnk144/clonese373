import React from 'react';
import type { SrsStats } from '@legacy/types';

export const VocabStatsRow: React.FC<{ stats: SrsStats | null }> = ({ stats }) => {
  if (!stats) return null;
  const reviewed = stats.reviewed ?? Math.max(0, stats.total - stats.new);
  const items: [string, number][] = [
    ['Đến hạn', stats.due],
    ['Tổng thẻ', stats.total],
    ['Đã ôn tập', reviewed],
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
