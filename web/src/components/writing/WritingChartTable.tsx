import React from 'react';
import type { WritingChart } from '../../types/usecases';

/** Task 1 charts are shown as plain tables; for pie charts each column is a year and each row a slice. */
export const WritingChartTable: React.FC<{ chart: WritingChart }> = ({ chart }) => (
  <div className="rounded-2xl border border-[#FFE0EC] bg-white overflow-hidden">
    <div className="px-4 py-2 bg-[#FFF9FC] border-b border-[#FFE0EC]">
      <div className="text-xs font-bold text-[#5B2B3F]">{chart.title}</div>
      <div className="text-[11px] text-[#8B6275]">Đơn vị: {chart.unit}</div>
    </div>
    <div className="overflow-x-auto">
      <table className="w-full text-xs text-left">
        <thead>
          <tr className="text-[#8B6275] border-b border-[#FFE0EC]">
            {chart.columns.map((c) => (
              <th key={c} className="px-4 py-2 font-bold">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[#FFE0EC]/60">
          {chart.rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j} className={`px-4 py-2 ${j === 0 ? 'font-bold text-[#5B2B3F]' : 'font-mono'}`}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
);
