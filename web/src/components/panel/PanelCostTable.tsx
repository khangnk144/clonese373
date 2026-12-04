import React from 'react';
import { ChevronDown } from 'lucide-react';
import type { PanelResult, PanelUsage } from '../../types/usecases';

const ROW_NAMES: Record<string, string> = {
  examiner_a: 'Giám khảo A',
  examiner_b: 'Giám khảo B',
  moderator: 'Moderator',
};

const cell = (v: number | null | undefined, digits = 0): string =>
  v === null || v === undefined ? 'không báo' : v.toFixed(digits);

/** Tokens, estimated cost (only when prices are configured) and latency per call. */
export const PanelCostTable: React.FC<{ cost: NonNullable<PanelResult['cost']> }> = ({ cost }) => {
  const rows: [string, PanelUsage][] = Object.entries(cost.per_call);
  const num = 'py-1.5 pr-3 tabular-nums';
  return (
    <details className="group rounded-2xl border border-[#F3E3E3] bg-white">
      <summary className="cursor-pointer list-none px-4 py-3 text-sm font-semibold text-[#45303F] flex items-center justify-between gap-2">
        Chi phí và độ trễ
        <ChevronDown className="w-4 h-4 text-[#75606F] transition-transform group-open:rotate-180" aria-hidden="true" />
      </summary>
      <div className="px-4 pb-4 space-y-3 border-t border-[#F3E3E3] pt-3 overflow-x-auto">
        <table className="w-full text-sm min-w-[32rem]">
          <thead>
            <tr className="text-left text-[#75606F]">
              <th className="py-1 pr-3 font-semibold">Lượt</th>
              <th className="py-1 pr-3 font-semibold">Lần gọi mô hình</th>
              <th className="py-1 pr-3 font-semibold">Token vào</th>
              <th className="py-1 pr-3 font-semibold">Token ra</th>
              <th className="py-1 pr-3 font-semibold">USD ước tính</th>
              <th className="py-1 font-semibold">Độ trễ (ms)</th>
            </tr>
          </thead>
          <tbody className="text-[#45303F]">
            {rows.map(([name, u]) => (
              <tr key={name} className="border-t border-[#F3E3E3]">
                <td className="py-1.5 pr-3 font-semibold">{ROW_NAMES[name] ?? name}</td>
                <td className={num}>{u.calls}</td>
                <td className={num}>{cell(u.prompt_tokens)}</td>
                <td className={num}>{cell(u.completion_tokens)}</td>
                <td className={num}>{cell(u.cost_usd, 4)}</td>
                <td className="py-1.5 tabular-nums">{u.latency_ms}</td>
              </tr>
            ))}
            <tr className="border-t border-[#E9D3D3] font-semibold">
              <td className="py-1.5 pr-3">Tổng</td>
              <td className={num}>{cost.calls}</td>
              <td className={num}>{cell(cost.prompt_tokens)}</td>
              <td className={num}>{cell(cost.completion_tokens)}</td>
              <td className={num}>{cell(cost.estimated_usd, 4)}</td>
              <td className="py-1.5 tabular-nums">{cost.wall_ms} (tổng thời gian thực)</td>
            </tr>
          </tbody>
        </table>
        <p className="text-xs text-[#75606F]">
          Hai giám khảo chạy song song nên thời gian thực nhỏ hơn tổng độ trễ từng lượt. Chi phí USD chỉ hiện khi máy chủ
          được cấu hình đơn giá; nếu không, ô hiện "không báo".
        </p>
      </div>
    </details>
  );
};
