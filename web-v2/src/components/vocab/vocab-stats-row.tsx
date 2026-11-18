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
    <dl className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
      {items.map(([label, value]) => (
        <div key={label} className="rounded-2xl border border-line bg-cream-100 py-2">
          <dd className="font-display text-xl font-bold text-blush-600">{value}</dd>
          <dt className="text-xs text-ink-soft">{label}</dt>
        </div>
      ))}
    </dl>
  );
};
