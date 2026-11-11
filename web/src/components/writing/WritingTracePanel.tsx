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
    <section className="rounded-2xl bg-white border border-[#FFE0EC] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full px-4 py-3 bg-[#FFF9FC] hover:bg-[#FFEBF3] flex items-center justify-between text-left transition-colors cursor-pointer"
      >
        <span className="font-bold text-xs text-[#5B2B3F] flex items-center gap-2">
          <Activity className="w-4 h-4 text-[#FF6FA5]" /> Tiến trình agent ({events.length} bước)
        </span>
        {open ? <ChevronUp className="w-4 h-4 text-gray-400" /> : <ChevronDown className="w-4 h-4 text-gray-400" />}
      </button>
      {open && (
        <div className="p-4 border-t border-[#FFE0EC] text-xs text-[#5B2B3F]">
          {events.length === 0 ? (
            <span className="text-[#8B6275]">Chưa có sự kiện nào.</span>
          ) : (
            <ol className="space-y-1 max-h-72 overflow-y-auto">
              {events.map((e, i) => (
                <li key={i} className="flex gap-3">
                  <span className="font-mono text-[10px] text-[#8B6275] flex-shrink-0 w-16">
                    {new Date(e.timestamp * 1000).toLocaleTimeString('vi-VN')}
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
