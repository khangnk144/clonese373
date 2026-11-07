import React, { useState } from 'react';
import { Clock, Check, Copy, Download } from 'lucide-react';
import type { Part, SessionView } from '../types';
import { api } from '../services/api-client';
import { formatClock, copyText } from '../services/sessionDownloads';

const currentPartNumber = (part: Part): 1 | 2 | 3 | null =>
  part === 'part1' ? 1 : part === 'part2_prepare' || part === 'part2' ? 2 : part === 'part3' ? 3 : null;

const PART_TITLES: Record<1 | 2 | 3, string> = {
  1: 'Part 1',
  2: 'Part 2 (Cue Card)',
  3: 'Part 3',
};

interface ExamSidebarProps {
  session: SessionView;
  elapsedSeconds: number;
}

export const ExamSidebar: React.FC<ExamSidebarProps> = ({ session, elapsedSeconds }) => {
  const [copied, setCopied] = useState(false);
  const active = currentPartNumber(session.part);
  const { by_part, planned } = session.progress;

  const copyCode = () => {
    void copyText(session.code).then((ok) => {
      if (!ok) return;
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  return (
    <aside className="lg:col-span-4 space-y-5 lg:sticky lg:top-20">
      <div className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] space-y-3 shadow-xs">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold text-[#8B6275] uppercase tracking-wider flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-[#FF6FA5]" />
            <span>Thời gian làm bài</span>
          </span>
          <span className="text-[11px] font-mono text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md font-bold">
            LIVE
          </span>
        </div>
        <div className="bg-[#FFF9FC] border border-[#FFE6F0] rounded-xl p-3 text-center">
          <span className="text-[10px] text-[#8B6275] uppercase block font-semibold">Đã trôi qua</span>
          <span className="font-mono text-xl font-extrabold text-[#5B2B3F]">{formatClock(elapsedSeconds)}</span>
        </div>
      </div>

      <div className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] space-y-3 shadow-xs text-xs">
        <div className="flex items-center justify-between">
          <span className="font-bold text-[#5B2B3F]">Mã phiên làm bài:</span>
          <div className="flex items-center gap-1 bg-[#FFF5F9] border border-[#FFCCD9] px-2 py-0.5 rounded-lg font-mono font-bold text-[#E04A86]">
            <span>{session.code}</span>
            <button onClick={copyCode} className="p-1 hover:text-[#5B2B3F] text-[#8B6275]" title="Sao chép mã phiên">
              {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
            </button>
          </div>
        </div>
        <p className="text-[11px] text-[#8B6275]">Máy chủ tự lưu sau mỗi lượt trả lời.</p>
        <a
          href={api.exportUrl(session.session_id)}
          download
          className="w-full py-2 px-3 rounded-xl bg-white hover:bg-[#FFF9FC] border border-[#FFE0EC] text-[#5B2B3F] font-semibold flex items-center justify-center gap-1.5 transition-colors"
        >
          <Download className="w-3.5 h-3.5 text-[#FF6FA5]" />
          <span>⬇ Xuất file (.json)</span>
        </a>
      </div>

      <div className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] space-y-4 shadow-xs">
        <div className="flex items-center justify-between border-b border-[#FFE0EC] pb-2.5">
          <span className="text-xs font-bold text-[#5B2B3F] uppercase tracking-wider">Tiến độ (Question Palette)</span>
          <span className="text-[11px] font-mono text-[#8B6275]">
            {session.progress.answered}/{session.progress.total} đã trả lời
          </span>
        </div>

        <div className="grid grid-cols-3 gap-1.5 text-[10px] text-[#8B6275] pb-2 border-b border-[#FFE0EC]">
          <div className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-[#E04A86]" />
            <span>Đã trả lời</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-[#FFE0EC] border-2 border-[#FF6FA5]" />
            <span>Đang hỏi</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-white border border-gray-300" />
            <span>Chưa tới</span>
          </div>
        </div>

        <div className="space-y-3">
          {([1, 2, 3] as const).map((p) => {
            const total = planned[String(p) as keyof typeof planned];
            if (total <= 0) return null;
            const done = by_part[String(p) as keyof typeof by_part];
            return (
              <div key={p} className="space-y-1.5 pt-2 first:pt-0 first:border-t-0 border-t border-[#FFE0EC]">
                <div className="flex items-center justify-between text-[11px] font-bold text-[#8B6275]">
                  <span>{PART_TITLES[p]}</span>
                  <span className={`font-mono ${active === p ? 'text-[#E04A86]' : 'text-gray-400'}`}>
                    {done}/{total} {active === p && '• đang mở'}
                  </span>
                </div>
                <div className="grid grid-cols-5 gap-2">
                  {Array.from({ length: total }, (_, i) => {
                    const answered = i < done;
                    const isCurrent = active === p && i === done;
                    return (
                      <span
                        key={i}
                        className={`h-9 rounded-xl font-bold text-xs font-mono flex items-center justify-center ${
                          answered
                            ? 'bg-[#E04A86] text-white shadow-2xs'
                            : isCurrent
                            ? 'bg-[#FFE0EC] border-2 border-[#FF6FA5] text-[#5B2B3F]'
                            : 'bg-white border border-gray-200 text-gray-400'
                        }`}
                      >
                        {i + 1}
                      </span>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );
};
