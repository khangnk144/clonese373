import React, { useEffect, useRef, useState } from 'react';
import { Check, Copy, LogOut, RefreshCw } from 'lucide-react';
import type { SessionView } from '@legacy/types';
import { copyText } from '@legacy/services/sessionDownloads';

interface ExamSessionControlsProps {
  session: SessionView;
  /** An agent step is in flight: leaving or reloading the session is disabled. */
  busy: boolean;
  onExit: () => void;
  /** Re-fetches the session from the server (no local saving exists). */
  onRefresh: () => Promise<void>;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-1';

// Lives in the sticky nav row so code / reload / exit stay reachable while the exam page scrolls (as in v1's header).
// No mode label here: the exam room already shows it, and with logo + 5 tabs it pushed "Thoát" off-screen at 1280px.
// The refresh error is positioned against the sticky header (nearest positioned ancestor), so it shows at every width.
export const ExamSessionControls: React.FC<ExamSessionControlsProps> = ({ session, busy, onExit, onRefresh }) => {
  const [copied, setCopied] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const copiedTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (copiedTimer.current) clearTimeout(copiedTimer.current);
    },
    []
  );

  const handleCopyCode = () => {
    void copyText(session.code).then((ok) => {
      if (!ok) return;
      setCopied(true);
      if (copiedTimer.current) clearTimeout(copiedTimer.current);
      copiedTimer.current = setTimeout(() => setCopied(false), 2000);
    });
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    setRefreshError(null);
    try {
      await onRefresh();
    } catch (err) {
      setRefreshError(err instanceof Error ? err.message : 'Không tải lại được phiên.');
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <>
      <div className="flex shrink-0 items-center gap-2">
        <div className="flex items-center gap-1 rounded-full border border-line bg-surface py-1 pl-3 pr-1.5 font-mono text-xs font-bold text-blush-600">
          <span className="mr-1 hidden font-sans text-[10px] font-medium uppercase text-ink-soft sm:inline">Phiên:</span>
          <span>{session.code}</span>
          <button
            type="button"
            onClick={handleCopyCode}
            className={`ml-1 rounded-full p-1 text-ink-soft transition-colors hover:bg-cream-100 hover:text-ink ${FOCUS_RING}`}
            title="Sao chép mã phiên"
            aria-label="Sao chép mã phiên"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
          </button>
        </div>

        <button
          type="button"
          onClick={handleRefresh}
          disabled={refreshing || busy}
          className={`flex items-center gap-1.5 rounded-full border border-blush-200 bg-blush-50 px-2.5 py-1.5 text-xs font-bold text-blush-600 transition-colors hover:bg-blush-100 disabled:opacity-60 ${FOCUS_RING}`}
          title="Tải lại phiên từ máy chủ (máy chủ đã tự lưu mỗi bước)"
          aria-label="Tải lại phiên"
        >
          <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} aria-hidden="true" />
          <span className="hidden xl:inline">Tải lại</span>
        </button>

        <button
          type="button"
          onClick={onExit}
          disabled={busy}
          className={`flex items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink-soft transition-colors hover:bg-cream-200 hover:text-ink disabled:opacity-60 ${FOCUS_RING}`}
          title="Về màn hình chọn phiên (các lượt đã gửi đã được máy chủ lưu; câu trả lời chưa gửi sẽ mất)"
          aria-label="Thoát phòng thi"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          <span className="hidden xl:inline">Thoát</span>
        </button>
      </div>

      {refreshError && (
        <p
          role="alert"
          className="absolute inset-x-0 top-full border-b border-red-200 bg-red-50 px-4 py-1.5 text-center text-xs text-red-700"
        >
          {refreshError}
        </p>
      )}
    </>
  );
};
