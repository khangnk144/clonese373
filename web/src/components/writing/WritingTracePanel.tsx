import React, { useState } from 'react';
import { Activity, ChevronDown, ChevronUp } from 'lucide-react';
import type { TraceEvent } from '../../types';
import { writingEventLabel } from '../../services/writingEventLabels';

/** UC-02: tiến trình agent của lần chấm (metadata, không chứa nội dung bài viết). */
export const WritingTracePanel: React.FC<{ events: TraceEvent[]; defaultOpen?: boolean }> = ({
  events,
  defaultOpen = false,
}) => {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <section className="rounded-2xl bg-white border border-[#F3E3E3] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full px-4 py-3 bg-white hover:bg-[#FFF5F8] flex items-center justify-between text-left transition-colors cursor-pointer"
      >
        <span className="font-semibold text-sm text-[#45303F] flex items-center gap-2">
          <Activity className="w-4 h-4 text-[#75606F]" /> Các bước chấm bài ({events.length})
        </span>
        {open ? <ChevronUp className="w-4 h-4 text-[#75606F]" /> : <ChevronDown className="w-4 h-4 text-[#75606F]" />}
      </button>
      {open && (
        <div className="p-4 border-t border-[#F3E3E3] text-sm text-[#45303F]">
          {events.length === 0 ? (
            <span className="text-[#75606F]">Chưa có sự kiện nào.</span>
          ) : (
            <ol className="space-y-1 max-h-72 overflow-y-auto">
              {events.map((e, i) => (
                <li key={i} className="flex gap-3">
                  <span className="text-xs text-[#75606F] flex-shrink-0 w-12 tabular-nums">
                    {new Date(e.timestamp * 1000).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}
                  </span>
                  <span>{writingEventLabel(e)}</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </section>
  );
};
