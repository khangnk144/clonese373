import React, { useEffect, useState } from 'react';
import { ChevronDown, ChevronUp, Loader2, Activity } from 'lucide-react';
import type { TraceEvent } from '../types';
import { api, ApiError } from '../services/api-client';
import { eventLabel } from '../services/eventLabels';

/** UC-06: tiến trình agent của một request (metadata từ trace, không có nội dung câu trả lời). */
export const SrsTracePanel: React.FC<{ runId: string }> = ({ runId }) => {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [events, setEvents] = useState<TraceEvent[] | null>(null);
  const [error, setError] = useState('');

  // Mỗi request có run_id mới: bỏ dữ liệu cũ để lần mở kế tiếp tải đúng tiến trình.
  useEffect(() => {
    setEvents(null);
    setError('');
  }, [runId]);

  useEffect(() => {
    if (!open || events) return;
    let cancelled = false;
    setLoading(true);
    setError('');
    api
      .srsTrace(runId)
      .then((rows) => !cancelled && setEvents(rows))
      .catch((e) => !cancelled && setError(e instanceof ApiError ? e.detail : 'Không tải được tiến trình agent.'))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [open, events, runId]);

  return (
    <section className="rounded-2xl bg-white border border-[#FFE0EC] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full px-4 py-3 bg-[#FFF9FC] hover:bg-[#FFEBF3] flex items-center justify-between text-left transition-colors cursor-pointer"
      >
        <span className="font-bold text-xs text-[#5B2B3F] flex items-center gap-2">
          <Activity className="w-4 h-4 text-[#FF6FA5]" /> Tiến trình agent
        </span>
        {open ? <ChevronUp className="w-4 h-4 text-gray-400" /> : <ChevronDown className="w-4 h-4 text-gray-400" />}
      </button>
      {open && (
        <div className="p-4 border-t border-[#FFE0EC] text-xs text-[#5B2B3F]">
          {loading && (
            <span className="flex items-center gap-2 text-[#8B6275]">
              <Loader2 className="w-4 h-4 animate-spin" /> Đang tải...
            </span>
          )}
          {error && <span className="text-red-700">{error}</span>}
          {events && events.length === 0 && <span className="text-[#8B6275]">Chưa có sự kiện nào.</span>}
          {events && events.length > 0 && (
            <ol className="space-y-1 max-h-72 overflow-y-auto">
              {events.map((e, i) => (
                <li key={i} className="flex gap-3">
                  <span className="font-mono text-[10px] text-[#8B6275] flex-shrink-0 w-16">
                    {new Date(e.timestamp * 1000).toLocaleTimeString('vi-VN')}
                  </span>
                  <span>{eventLabel(e)}</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </section>
  );
};
