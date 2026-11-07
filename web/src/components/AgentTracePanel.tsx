import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Loader2, Activity } from 'lucide-react';
import type { TraceEvent } from '../types';
import { api, ApiError } from '../services/api-client';
import { eventLabel } from '../services/eventLabels';

export const AgentTracePanel: React.FC<{ sessionId: string }> = ({ sessionId }) => {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [events, setEvents] = useState<TraceEvent[] | null>(null);
  const [error, setError] = useState('');

  const toggle = async () => {
    const next = !open;
    setOpen(next);
    if (!next || events) return;
    setLoading(true);
    setError('');
    try {
      setEvents(await api.trace(sessionId));
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : 'Không tải được tiến trình agent.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="stationery-card rounded-2xl bg-white border border-[#FFE0EC] overflow-hidden shadow-xs">
      <button
        type="button"
        onClick={toggle}
        className="w-full p-4 bg-[#FFF9FC] hover:bg-[#FFEBF3] flex items-center justify-between text-left transition-colors cursor-pointer"
      >
        <span className="font-bold text-xs sm:text-sm text-[#5B2B3F] flex items-center gap-2">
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
