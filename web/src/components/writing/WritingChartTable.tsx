import React from 'react';
import type { WritingChart } from '../../types/usecases';

/** Data table for a Task 1 chart (also the figure itself for "table" prompts); pie charts list one slice per row. */
export const WritingChartTable: React.FC<{ chart: WritingChart }> = ({ chart }) => (
  <div className="rounded-2xl border border-[#EADDE3] bg-white overflow-hidden">
    <div className="overflow-x-auto">
      <table className="w-full text-sm text-left border-collapse">
        <caption className="px-4 py-3 text-center bg-[#FFF9FC] border-b border-[#EADDE3]">
          <span className="block text-sm font-bold text-[#3F2A35] leading-snug">{chart.title}</span>
          <span className="block text-[11px] font-normal text-[#8B6275]">Đơn vị: {chart.unit}</span>
        </caption>
        <thead>
          <tr className="text-[#3F2A35] border-b-2 border-[#8B6275]/40">
            {chart.columns.map((c, j) => (
              <th key={c} scope="col" className={`px-4 py-2 font-bold ${j === 0 ? '' : 'text-right'}`}>
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {chart.rows.map((row, i) => (
            <tr key={i} className={i % 2 ? 'bg-[#FFF9FC]' : ''}>
              {row.map((cell, j) =>
                j === 0 ? (
                  <th key={j} scope="row" className="px-4 py-2 font-semibold text-[#3F2A35]">
                    {cell}
                  </th>
                ) : (
                  <td key={j} className="px-4 py-2 text-right tabular-nums text-[#3F2A35]">
                    {cell}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
);
