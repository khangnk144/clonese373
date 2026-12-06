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
    <div className="rounded-2xl p-4 bg-white border border-[#F3E3E3] space-y-3 text-sm">
      {waiting && (
        <div className="space-y-2" role="status">
          <div className="flex items-center gap-2 font-semibold text-[#C73C78]">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Đang xử lý, vui lòng chờ (chấm bài có thể mất vài chục giây)…</span>
          </div>
          <ul className="space-y-1 text-[#75606F] pl-1">
            <li className="text-xs font-semibold">Các bước dự kiến</li>
            {expectedLabels.map((l) => (
              <li key={l} className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#F5B3CB]" />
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
          className="px-4 py-2 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] text-white font-semibold flex items-center gap-2 cursor-pointer"
        >
          <RotateCw className="w-4 h-4" />
          <span>Thử lại</span>
        </button>
      )}

      {!waiting && lastEvents.length > 0 && (
        <details className="text-[#75606F]">
          <summary className="cursor-pointer font-medium flex items-center gap-1.5 w-fit">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 inline" /> Các bước vừa xử lý ({lastEvents.length})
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
