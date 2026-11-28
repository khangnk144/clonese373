import React, { useState } from 'react';
import { Activity, ChevronDown, ChevronUp } from 'lucide-react';
import type { TraceEvent } from '../../types';
import { panelEventLabel } from '../../services/panelLabels';

/** Coordination trace: metadata only (scores, diff, moderator called or not, final), no essay text. */
export const PanelTrace: React.FC<{ events: TraceEvent[] }> = ({ events }) => {
  const [open, setOpen] = useState(true);
  return (
    <section className="rounded-2xl bg-white border border-[#FFE0EC] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full px-4 py-3 bg-[#FFF9FC] hover:bg-[#FFEBF3] flex items-center justify-between text-left"
      >
        <span className="font-bold text-xs text-[#5B2B3F] flex items-center gap-2">
          <Activity className="w-4 h-4 text-[#FF6FA5]" /> Coordination trace ({events.length} sự kiện)
        </span>
        {open ? <ChevronUp className="w-4 h-4 text-gray-400" /> : <ChevronDown className="w-4 h-4 text-gray-400" />}
      </button>
      {open && (
        <ol className="p-4 border-t border-[#FFE0EC] text-xs text-[#5B2B3F] space-y-1 max-h-80 overflow-y-auto">
          {events.map((e, i) => (
            <li key={i} className="flex gap-3">
              <span className="font-mono text-[10px] text-[#8B6275] shrink-0 w-16">
                {new Date(e.timestamp * 1000).toLocaleTimeString('vi-VN')}
              </span>
              <span>{panelEventLabel(e)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
};
