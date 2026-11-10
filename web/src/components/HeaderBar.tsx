import React, { useState } from 'react';
import { Copy, Check, RefreshCw, LogOut, Menu } from 'lucide-react';
import type { SessionView } from '../types';
import type { UsecaseId } from '../types/usecases';
import { MODE_LABELS, copyText } from '../services/sessionDownloads';

interface HeaderBarProps {
  currentUsecase: UsecaseId;
  currentScreen: 'home' | 'exam' | 'results';
  session: SessionView | null;
  onNavigateHome: () => void;
  onOpenMobileMenu: () => void;
  /** Re-fetches the session from the server (no local saving exists). */
  onRefresh: () => Promise<void>;
  /** An agent step is in flight: leaving or reloading the session is disabled. */
  busy: boolean;
}

export const HeaderBar: React.FC<HeaderBarProps> = ({
  currentUsecase,
  currentScreen,
  session,
  onNavigateHome,
  onOpenMobileMenu,
  onRefresh,
  busy,
}) => {
  const [copied, setCopied] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const pageTitles: Record<UsecaseId, string> = {
    home: 'Trang chủ',
    'uc03-speaking': 'Speaking Mock Test',
    'uc01-placement': 'Kiểm Tra Trình Độ',
    'uc02-writing': 'Chấm Writing Task 1 & 2',
    'uc06-srs': 'Ôn Luyện Từ Vựng',
    'uc07-panel': 'Hội Đồng Giám Khảo',
    'uc09-longtest': 'Thi Toàn Diện',
    'uc10-reports': 'Báo Cáo & Nhận Xét',
  };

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
    <header className="sticky top-0 z-30 bg-white/90 backdrop-blur-md border-b border-[#FFE0EC] shadow-sm">
      <div className="w-full min-w-0 px-3 sm:px-6 h-16 flex items-center justify-between gap-2">
        <div className="min-w-0 flex items-center gap-2">
          <button
            onClick={onOpenMobileMenu}
            className="md:hidden shrink-0 p-2 rounded-lg text-[#8B6275] hover:bg-[#FFF0F5] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E04A86]"
            title="Mở menu"
            aria-label="Mở menu"
          >
            <Menu className="w-5 h-5" />
          </button>
          <h1 className="min-w-0 truncate font-bold text-base sm:text-lg text-[#5B2B3F]">
            {pageTitles[currentUsecase]}
          </h1>
        </div>

        {currentUsecase === 'uc03-speaking' && currentScreen === 'exam' && session ? (
          <div className="flex items-center gap-2 sm:gap-3">
            <div className="flex items-center gap-1 bg-[#FFF5F9] border border-[#FFE0EC] rounded-xl px-2.5 py-1 text-xs font-mono font-bold text-[#E04A86]">
              <span className="text-[10px] text-[#8B6275] font-sans font-medium uppercase mr-1 hidden sm:inline">
                Phiên:
              </span>
              <span>{session.code}</span>
              <button
                onClick={handleCopyCode}
                className="ml-1 p-1 hover:bg-[#FFE0EC] rounded text-[#8B6275] hover:text-[#5B2B3F] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E04A86]"
                title="Sao chép mã phiên"
                aria-label="Sao chép mã phiên"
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
              aria-label="Tải lại phiên"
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
              aria-label="Thoát phòng thi"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Thoát</span>
            </button>
          </div>
        ) : null}
      </div>
    </header>
  );
};
