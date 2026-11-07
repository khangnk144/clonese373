import React, { useState } from 'react';
import { Copy, Check, RefreshCw, LogOut } from 'lucide-react';
import type { SessionView } from '../types';
import { MODE_LABELS, copyText } from '../services/sessionDownloads';

interface HeaderBarProps {
  currentScreen: 'home' | 'exam' | 'results';
  session: SessionView | null;
  onNavigateHome: () => void;
  /** Re-fetches the session from the server (no local saving exists). */
  onRefresh: () => Promise<void>;
  /** An agent step is in flight: leaving or reloading the session is disabled. */
  busy: boolean;
}

export const HeaderBar: React.FC<HeaderBarProps> = ({
  currentScreen,
  session,
  onNavigateHome,
  onRefresh,
  busy,
}) => {
  const [copied, setCopied] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);

  const handleCopyCode = () => {
    if (!session) return;
    void copyText(session.code).then((ok) => {
      if (!ok) return;
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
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
    <header className="sticky top-0 z-40 bg-white/90 backdrop-blur-md border-b border-[#FFE0EC] shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={onNavigateHome}
            className="flex items-center gap-2.5 text-left group transition-transform active:scale-95"
            title="Về trang chủ CozySpeak"
          >
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-[#FFE0EC] via-[#FFB8D2] to-[#FF6FA5] flex items-center justify-center text-xl shadow-sm border border-[#FFA6C0]/40 group-hover:rotate-6 transition-transform">
              🎀
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-base sm:text-lg tracking-tight text-[#5B2B3F] group-hover:text-[#E04A86] transition-colors">
                  Speaking Practice
                </span>
                <span className="hidden md:inline-block text-[11px] font-semibold font-mono px-2 py-0.5 rounded-full bg-[#FFEBF3] text-[#E04A86] border border-[#FFCCD9]">
                  CozySpeak
                </span>
              </div>
              <p className="text-[11px] text-[#8B6275] -mt-0.5 hidden sm:block">
                IELTS Mock Test · Pastel Stationery
              </p>
            </div>
          </button>
        </div>

        {currentScreen === 'exam' && session ? (
          <div className="flex items-center gap-2 sm:gap-3">
            <div className="flex items-center gap-1 bg-[#FFF5F9] border border-[#FFE0EC] rounded-xl px-2.5 py-1 text-xs font-mono font-bold text-[#E04A86]">
              <span className="text-[10px] text-[#8B6275] font-sans font-medium uppercase mr-1 hidden sm:inline">
                Phiên:
              </span>
              <span>{session.code}</span>
              <button
                onClick={handleCopyCode}
                className="ml-1 p-1 hover:bg-[#FFE0EC] rounded text-[#8B6275] hover:text-[#5B2B3F] transition-colors"
                title="Sao chép mã phiên"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
              </button>
            </div>

            <div className="hidden lg:flex items-center gap-1.5 px-3 py-1 rounded-xl bg-[#FFF9FC] border border-[#FFE6F0] text-xs font-semibold text-[#5B2B3F]">
              <span>🌸</span>
              <span className="truncate max-w-[220px]">{MODE_LABELS[session.mode] ?? session.mode}</span>
            </div>

            <button
              onClick={handleRefresh}
              disabled={refreshing || busy}
              className="px-3 py-1.5 rounded-xl bg-[#FFF0F5] hover:bg-[#FFE0EC] border border-[#FFB8D2] text-[#E04A86] text-xs font-bold flex items-center gap-1.5 transition-all shadow-xs active:scale-95 disabled:opacity-60"
              title="Tải lại phiên từ máy chủ (máy chủ đã tự lưu mỗi bước)"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">Tải lại</span>
            </button>
            {refreshError && (
              <span className="text-[10px] text-red-700 hidden md:inline">{refreshError}</span>
            )}

            <button
              onClick={onNavigateHome}
              disabled={busy}
              className="px-3 py-1.5 rounded-xl bg-white hover:bg-[#FFF0F5] border border-[#FFE0EC] text-[#8B6275] hover:text-[#E04A86] text-xs font-semibold flex items-center gap-1.5 transition-colors shadow-xs disabled:opacity-60"
              title="Về trang chủ (các lượt đã gửi đã được máy chủ lưu; câu trả lời chưa gửi sẽ mất)"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Thoát</span>
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <span className="text-xs text-[#8B6275] hidden sm:inline-block font-medium">
              Phòng thi thử thông minh 🌸
            </span>
            <button
              onClick={onNavigateHome}
              className="text-xs font-semibold px-3.5 py-1.5 rounded-xl bg-[#FFF0F5] border border-[#FFE0EC] text-[#E04A86] hover:bg-[#FFE0EC] transition-colors"
            >
              Trang chủ
            </button>
          </div>
        )}
      </div>
    </header>
  );
};
