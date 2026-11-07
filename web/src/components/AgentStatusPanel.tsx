import React from 'react';
import { Loader2, AlertCircle, RotateCw, CheckCircle2 } from 'lucide-react';
import type { TraceEvent } from '../types';
import { eventLabel } from '../services/eventLabels';

interface AgentStatusPanelProps {
  waiting: boolean;
  expectedLabels: string[];
  lastEvents: TraceEvent[];
  errorDetail: string | null;
  /** Show the retry button (502 or a loaded session with pending_action). */
  canRetry: boolean;
  pendingNote: string | null;
  onRetry: () => void;
}

export const AgentStatusPanel: React.FC<AgentStatusPanelProps> = ({
  waiting,
  expectedLabels,
  lastEvents,
  errorDetail,
  canRetry,
  pendingNote,
  onRetry,
}) => {
  if (!waiting && !errorDetail && !canRetry && lastEvents.length === 0) return null;

  return (
    <div className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] space-y-3 shadow-xs text-xs">
      {waiting && (
        <div className="space-y-2" role="status">
          <div className="flex items-center gap-2 font-bold text-[#E04A86]">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Agent đang xử lý, vui lòng chờ (đánh giá có thể mất vài chục giây)...</span>
          </div>
          <ul className="space-y-1 text-[#8B6275] pl-1">
            <li className="text-[10px] uppercase font-semibold tracking-wider">Các bước dự kiến</li>
            {expectedLabels.map((l) => (
              <li key={l} className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#FFB8D2]" />
                {l}
              </li>
            ))}
          </ul>
        </div>
      )}

      {!waiting && errorDetail && (
        <div className="flex items-start gap-2 text-red-800 bg-[#FFF0F2] border border-[#FFB8C6] rounded-xl p-3" role="alert">
          <AlertCircle className="w-4 h-4 text-red-600 flex-shrink-0 mt-0.5" />
          <span>{errorDetail}</span>
        </div>
      )}

      {!waiting && !errorDetail && canRetry && pendingNote && (
        <p className="text-[#A66300] bg-[#FFFDF7] border border-[#FFE499] rounded-xl p-3">{pendingNote}</p>
      )}

      {!waiting && canRetry && (
        <button
          onClick={onRetry}
          className="px-4 py-2 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] text-white font-bold flex items-center gap-2 cursor-pointer"
        >
          <RotateCw className="w-3.5 h-3.5" />
          <span>Thử lại bước agent</span>
        </button>
      )}

      {!waiting && lastEvents.length > 0 && (
        <details className="text-[#8B6275]">
          <summary className="cursor-pointer font-semibold flex items-center gap-1.5 w-fit">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 inline" /> Các bước agent vừa chạy ({lastEvents.length})
          </summary>
          <ul className="mt-2 space-y-0.5 pl-5 list-disc">
            {lastEvents.map((e, i) => (
              <li key={i}>{eventLabel(e)}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
};
