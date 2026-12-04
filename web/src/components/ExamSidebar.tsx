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
    <aside className="lg:col-span-4 space-y-4 lg:sticky lg:top-20">
      <div className="rounded-2xl p-4 bg-white border border-[#F3E3E3] space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-sm font-semibold text-[#45303F] flex items-center gap-1.5">
            <Clock className="w-4 h-4 text-[#75606F]" aria-hidden="true" />
            <span>Thời gian làm bài</span>
          </span>
          <span className="text-xs font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full">Đang chạy</span>
        </div>
        <p className="text-3xl font-semibold tabular-nums text-[#45303F] text-center py-1">
          {formatClock(elapsedSeconds)}
        </p>
      </div>

      <div className="rounded-2xl p-4 bg-white border border-[#F3E3E3] space-y-3 text-sm">
        <div className="flex items-center justify-between gap-2">
          <span className="font-semibold text-[#45303F]">Mã phiên</span>
          <div className="flex items-center gap-1 bg-[#FFF5F8] px-2.5 py-0.5 rounded-full font-semibold tabular-nums text-[#C73C78]">
            <span>{session.code}</span>
            <button onClick={copyCode} className="p-1 hover:text-[#A8305F] text-[#75606F] cursor-pointer" title="Sao chép mã phiên" aria-label="Sao chép mã phiên">
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
            </button>
          </div>
        </div>
        <p className="text-xs text-[#75606F]">Máy chủ tự lưu sau mỗi lượt trả lời.</p>
        <a
          href={api.exportUrl(session.session_id)}
          download
          className="w-full py-2 px-3 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-[#45303F] font-medium flex items-center justify-center gap-1.5 transition-colors"
        >
          <Download className="w-4 h-4 text-[#75606F]" />
          <span>Tải về (.json)</span>
        </a>
      </div>

      <div className="rounded-2xl p-4 bg-white border border-[#F3E3E3] space-y-4">
        <div className="flex items-center justify-between border-b border-[#F3E3E3] pb-2.5">
          <span className="text-sm font-semibold text-[#45303F]">Tiến độ</span>
          <span className="text-xs tabular-nums text-[#75606F]">
            {session.progress.answered}/{session.progress.total} đã trả lời
          </span>
        </div>

        <div className="space-y-3">
          {([1, 2, 3] as const).map((p) => {
            const total = planned[String(p) as keyof typeof planned];
            if (total <= 0) return null;
            const done = by_part[String(p) as keyof typeof by_part];
            return (
              <div key={p} className="space-y-1.5 pt-3 first:pt-0 first:border-t-0 border-t border-[#F3E3E3]">
                <div className="flex items-center justify-between text-xs font-semibold text-[#75606F]">
                  <span>{PART_TITLES[p]}</span>
                  <span className={`tabular-nums ${active === p ? 'text-[#C73C78]' : ''}`}>
                    {done}/{total}
                    {active === p && ' · đang làm'}
                  </span>
                </div>
                <div className="grid grid-cols-5 gap-2">
                  {Array.from({ length: total }, (_, i) => {
                    const answered = i < done;
                    const isCurrent = active === p && i === done;
                    return (
                      <span
                        key={i}
                        className={`h-9 rounded-xl font-semibold text-sm tabular-nums flex items-center justify-center ${
                          answered
                            ? 'bg-[#C73C78] text-white'
                            : isCurrent
                            ? 'bg-white border-2 border-[#C73C78] text-[#C73C78]'
                            : 'bg-white border border-[#F3E3E3] text-[#75606F]/60'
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
        <div className="flex items-center gap-4 text-xs text-[#75606F] border-t border-[#F3E3E3] pt-3">
          <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#C73C78]" />Đã trả lời</span>
          <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full border-2 border-[#C73C78]" />Đang hỏi</span>
          <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full border border-[#F3E3E3]" />Chưa tới</span>
        </div>
      </div>
    </aside>
  );
};
