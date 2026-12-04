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
      setError(e instanceof ApiError ? e.detail : 'Không tải được các bước xử lý.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="rounded-2xl bg-white border border-[#F3E3E3] overflow-hidden">
      <button
        type="button"
        onClick={toggle}
        className="w-full p-4 bg-white hover:bg-[#FFF5F8] flex items-center justify-between text-left transition-colors cursor-pointer"
      >
        <span className="font-semibold text-sm text-[#45303F] flex items-center gap-2">
          <Activity className="w-4 h-4 text-[#75606F]" /> Các bước xử lý
        </span>
        {open ? <ChevronUp className="w-4 h-4 text-[#75606F]" /> : <ChevronDown className="w-4 h-4 text-[#75606F]" />}
      </button>
      {open && (
        <div className="p-4 border-t border-[#F3E3E3] text-sm text-[#45303F]">
          {loading && (
            <span className="flex items-center gap-2 text-[#75606F]">
              <Loader2 className="w-4 h-4 animate-spin" /> Đang tải...
            </span>
          )}
          {error && <span className="text-red-700">{error}</span>}
          {events && events.length === 0 && <span className="text-[#75606F]">Chưa có sự kiện nào.</span>}
          {events && events.length > 0 && (
            <ol className="space-y-1 max-h-72 overflow-y-auto">
              {events.map((e, i) => (
                <li key={i} className="flex gap-3">
                  <span className="text-xs tabular-nums text-[#75606F] flex-shrink-0 w-12">
                    {new Date(e.timestamp * 1000).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}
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
