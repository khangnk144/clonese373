import React from 'react';
import type { SkillId, TimelinePoint } from '../../types/reports';
import { formatBand, formatDate, SKILL_COLORS, SKILL_NAMES, SKILL_ORDER, SOURCE_SHORT } from './report-labels';
import type { BandSource } from '../../types/reports';

const W = 560;
const H = 220;
const PAD = { left: 34, right: 12, top: 12, bottom: 28 };

interface Props {
  timeline: Record<SkillId, TimelinePoint[]>;
}

/** Per-skill band by ISO week (plain SVG). A week with no visible band is a gap in the line. */
export const TimelineChart: React.FC<Props> = ({ timeline }) => {
  const weeks = timeline.writing?.map((p) => p.week_start) ?? [];
  const bands = SKILL_ORDER.flatMap((s) => timeline[s] ?? []).flatMap((p) => (p.band === null ? [] : [p.band]));
  if (weeks.length === 0 || bands.length === 0) {
    return <p className="text-sm text-[#75606F]">Chưa có điểm hiển thị nào để vẽ biểu đồ.</p>;
  }
  const lo = Math.max(0, Math.floor(Math.min(...bands)) - 1);
  const hi = Math.min(9, Math.ceil(Math.max(...bands)) + 1);
  const x = (i: number) => PAD.left + (weeks.length === 1 ? 0 : (i * (W - PAD.left - PAD.right)) / (weeks.length - 1));
  const y = (band: number) => PAD.top + ((hi - band) * (H - PAD.top - PAD.bottom)) / (hi - lo);

  const segments = (points: TimelinePoint[]): { i: number; band: number }[][] => {
    const out: { i: number; band: number }[][] = [];
    let current: { i: number; band: number }[] = [];
    points.forEach((p, i) => {
      if (p.band === null) {
        if (current.length) out.push(current);
        current = [];
      } else current.push({ i, band: p.band });
    });
    if (current.length) out.push(current);
    return out;
  };

  const ticks = Array.from({ length: hi - lo + 1 }, (_, k) => lo + k);
  return (
    <div className="space-y-2">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Biểu đồ band theo tuần của từng kỹ năng">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} stroke="#F3E3E3" strokeWidth={1} />
            <text x={PAD.left - 6} y={y(t) + 3} textAnchor="end" fontSize={10} fill="#75606F">
              {t}
            </text>
          </g>
        ))}
        {weeks.map((w, i) => (
          <text key={w} x={x(i)} y={H - 8} textAnchor="middle" fontSize={10} fill="#75606F">
            {formatDate(w)}
          </text>
        ))}
        {SKILL_ORDER.map((skill) => (
          <g key={skill} stroke={SKILL_COLORS[skill]} fill={SKILL_COLORS[skill]}>
            {segments(timeline[skill] ?? []).map((seg, k) => (
              <g key={k}>
                {seg.length > 1 && (
                  <polyline
                    fill="none"
                    strokeWidth={2}
                    points={seg.map((p) => `${x(p.i)},${y(p.band)}`).join(' ')}
                  />
                )}
                {seg.map((p) => (
                  <circle key={p.i} cx={x(p.i)} cy={y(p.band)} r={3.5} stroke="none">
                    <title>{`${SKILL_NAMES[skill]} tuần ${formatDate(weeks[p.i])}: ${formatBand(p.band)} (điểm ước lượng)`}</title>
                  </circle>
                ))}
              </g>
            ))}
          </g>
        ))}
      </svg>
      <ul className="flex flex-wrap gap-4 text-sm text-[#45303F]">
        {SKILL_ORDER.map((skill) => (
          <li key={skill} className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: SKILL_COLORS[skill] }} />
            {SKILL_NAMES[skill]}
          </li>
        ))}
      </ul>
      <details className="text-sm text-[#45303F]">
        <summary className="cursor-pointer font-semibold text-[#75606F]">Bảng số liệu và nguồn điểm từng tuần</summary>
        <table className="mt-2 w-full text-left">
          <thead>
            <tr className="text-[#75606F]">
              <th className="py-1">Kỹ năng</th>
              {weeks.map((w) => (
                <th key={w} className="py-1 font-medium tabular-nums">
                  {formatDate(w)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {SKILL_ORDER.map((skill) => (
              <tr key={skill} className="border-t border-[#F3E3E3] align-top">
                <td className="py-1 font-semibold">{SKILL_NAMES[skill]}</td>
                {(timeline[skill] ?? []).map((p) => (
                  <td key={p.week_start} className="py-1">
                    <span className="font-semibold tabular-nums">{formatBand(p.band)}</span>
                    {p.band !== null && (
                      <span className="block text-xs text-[#75606F]">
                        {Object.keys(p.sources)
                          .map((s) => SOURCE_SHORT[s as BandSource])
                          .join(', ')}
                      </span>
                    )}
                    {p.n_pending > 0 && <span className="block text-xs text-[#75606F]">+{p.n_pending} chờ duyệt</span>}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
};
