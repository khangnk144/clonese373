import React from 'react';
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
  return (
    <section className="p-5 rounded-2xl border border-[#FFE0EC] bg-white space-y-3">
      <h3 className="font-extrabold text-sm text-[#5B2B3F]">Chi phí và độ trễ</h3>
      <table className="w-full text-xs">
        <thead>
          <tr className="text-left text-[#8B6275]">
            <th className="py-1 font-bold">Lượt</th>
            <th className="py-1 font-bold">Lần gọi model</th>
            <th className="py-1 font-bold">Token vào</th>
            <th className="py-1 font-bold">Token ra</th>
            <th className="py-1 font-bold">USD ước tính</th>
            <th className="py-1 font-bold">Độ trễ (ms)</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, u]) => (
            <tr key={name} className="border-t border-[#FFE0EC]">
              <td className="py-1.5 font-bold text-[#5B2B3F]">{ROW_NAMES[name] ?? name}</td>
              <td className="py-1.5 font-mono">{u.calls}</td>
              <td className="py-1.5 font-mono">{cell(u.prompt_tokens)}</td>
              <td className="py-1.5 font-mono">{cell(u.completion_tokens)}</td>
              <td className="py-1.5 font-mono">{cell(u.cost_usd, 4)}</td>
              <td className="py-1.5 font-mono">{u.latency_ms}</td>
            </tr>
          ))}
          <tr className="border-t-2 border-[#FFCCD9] font-bold">
            <td className="py-1.5">Tổng</td>
            <td className="py-1.5 font-mono">{cost.calls}</td>
            <td className="py-1.5 font-mono">{cell(cost.prompt_tokens)}</td>
            <td className="py-1.5 font-mono">{cell(cost.completion_tokens)}</td>
            <td className="py-1.5 font-mono">{cell(cost.estimated_usd, 4)}</td>
            <td className="py-1.5 font-mono">{cost.wall_ms} (tổng thời gian thực)</td>
          </tr>
        </tbody>
      </table>
      <p className="text-[10px] text-[#8B6275]">
        Hai giám khảo chạy song song nên thời gian thực nhỏ hơn tổng độ trễ từng lượt. USD chỉ có khi cấu hình
        INPUT_USD_PER_MILLION và OUTPUT_USD_PER_MILLION; nếu không, hiển thị "không báo".
      </p>
    </section>
  );
};
