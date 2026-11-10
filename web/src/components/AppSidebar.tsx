import React from 'react';
import {
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react';
import type { UsecaseId } from '../types/usecases';

interface AppSidebarProps {
  currentUsecase: UsecaseId;
  onSelectUsecase: (uc: UsecaseId) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const USECASES_NAV: {
  id: UsecaseId;
  code: string;
  label: string;
  icon: string;
  badge: string;
  desc: string;
  tagColor: string;
}[] = [
  {
    id: 'uc01-placement',
    code: 'UC-01',
    label: 'Kiểm Tra Trình Độ',
    icon: '🎯',
    badge: '4 Kỹ năng',
    desc: 'Đánh giá ban đầu Listening, Reading, Writing, Speaking',
    tagColor: 'bg-[#FFF0F6] text-[#E04A86] border-[#FFCCD9]',
  },
  {
    id: 'uc06-srs',
    code: 'UC-06',
    label: 'Ôn Luyện Từ Vựng',
    icon: '🧠',
    badge: 'Flashcard',
    desc: 'Ghi nhớ từ vựng học thuật theo chu kỳ ngắt quãng',
    tagColor: 'bg-[#F0FDF4] text-emerald-700 border-emerald-200',
  },
  {
    id: 'uc02-writing',
    code: 'UC-02',
    label: 'Chấm Writing Task 1 & 2',
    icon: '✍️',
    badge: 'Chi tiết',
    desc: 'Chấm điểm 4 tiêu chí chuẩn IELTS kèm gợi ý sửa lỗi',
    tagColor: 'bg-[#EBF5FF] text-blue-700 border-blue-200',
  },
  {
    id: 'uc03-speaking',
    code: 'UC-03',
    label: 'Speaking Mock Test',
    icon: '🎀',
    badge: '3 Phần',
    desc: 'Phỏng vấn trực tiếp với giám khảo ảo qua 3 phần thi',
    tagColor: 'bg-[#FFE0EC] text-[#E04A86] border-[#FFCCD9]',
  },
  {
    id: 'uc07-panel',
    code: 'UC-07',
    label: 'Hội Đồng Giám Khảo',
    icon: '⚖️',
    badge: 'Khách quan',
    desc: 'Chấm chéo 2 giám khảo độc lập đảm bảo độ tin cậy',
    tagColor: 'bg-[#FFFBEB] text-amber-700 border-amber-200',
  },
  {
    id: 'uc09-longtest',
    code: 'UC-09',
    label: 'Thi Toàn Diện',
    icon: '⏱️',
    badge: '3 Giờ',
    desc: 'Phòng thi 4 kỹ năng có bấm giờ và tự động lưu bài',
    tagColor: 'bg-[#FAF5FF] text-purple-700 border-purple-200',
  },
  {
    id: 'uc10-reports',
    code: 'UC-10',
    label: 'Báo Cáo & Nhận Xét',
    icon: '📊',
    badge: 'Báo cáo',
    desc: 'Theo dõi tiến độ, xem nhận xét và biểu đồ phát triển',
    tagColor: 'bg-[#FDF2F8] text-pink-700 border-pink-200',
  },
];

export const AppSidebar: React.FC<AppSidebarProps> = ({
  currentUsecase,
  onSelectUsecase,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) => {
  return (
    <>
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <button
          type="button"
          aria-label="Đóng thanh bên bằng nền"
          title="Đóng thanh bên bằng nền"
          onClick={onCloseMobile}
          className="fixed inset-0 bg-black/40 backdrop-blur-xs z-40 md:hidden animate-fade-in cursor-default"
        />
      )}

      {/* Sidebar Container */}
      <aside
        aria-label="Thanh bên điều hướng"
        className={`fixed md:sticky top-0 left-0 z-50 h-screen w-80 bg-white/95 backdrop-blur-md border-r border-[#FFE0EC] flex flex-col transition-all duration-300 ease-in-out shadow-xs select-none ${
          collapsed ? 'md:w-20' : 'md:w-80'
        } ${mobileOpen ? 'w-80 translate-x-0' : '-translate-x-full md:translate-x-0'}`}
      >
        {/* Brand / Logo & Collapse Button Header */}
        <div className="h-16 border-b border-[#FFE0EC] px-3 flex items-center justify-between shrink-0 bg-[#FFFDFE]">
          <button
            onClick={() => {
              onSelectUsecase('home');
              onCloseMobile();
            }}
            className="min-w-0 flex items-center gap-3 text-left group overflow-hidden focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E04A86] rounded-xl"
            title="Về trang chủ CozySpeak"
            aria-label="Về trang chủ CozySpeak"
          >
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#FFE0EC] via-[#FFB8D2] to-[#FF6FA5] flex items-center justify-center text-xl shadow-xs border border-[#FFA6C0]/40 group-hover:rotate-6 transition-transform shrink-0">
              🎀
            </div>
            <div className={`min-w-0 ${collapsed ? 'md:hidden' : ''}`}>
              <span className="block font-extrabold text-base tracking-tight text-[#5B2B3F] group-hover:text-[#E04A86] whitespace-nowrap">
                CozySpeak
              </span>
              <span className="block text-[11px] text-[#8B6275] whitespace-nowrap -mt-0.5">
                Luyện thi IELTS Thông minh
              </span>
            </div>
          </button>

          <button
            onClick={onToggleCollapse}
            className="hidden md:flex shrink-0 items-center justify-center w-9 h-9 rounded-lg text-[#E04A86] hover:bg-[#FFE0EC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E04A86]"
            title={collapsed ? 'Mở rộng thanh bên' : 'Thu nhỏ thanh bên'}
            aria-label={collapsed ? 'Mở rộng thanh bên' : 'Thu nhỏ thanh bên'}
          >
            {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
          </button>

          {/* Mobile close drawer button */}
          <button
            onClick={onCloseMobile}
            className="md:hidden p-1.5 rounded-xl hover:bg-[#FFE0EC] text-[#8B6275]"
            title="Đóng menu"
            aria-label="Đóng menu"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className={`px-4 pt-3.5 pb-1 text-[11px] font-extrabold text-[#8B6275] uppercase tracking-wider ${collapsed ? 'md:hidden' : ''}`}>
          Danh mục chức năng
        </div>

        {/* Navigation Items List */}
        <nav className="flex-1 overflow-y-auto px-3 py-2 space-y-1.5">
          {USECASES_NAV.map((uc) => {
            const isSelected = uc.id === currentUsecase;
            return (
              <div key={uc.id} className="relative group">
                <button
                  onClick={() => {
                    onSelectUsecase(uc.id);
                    onCloseMobile();
                  }}
                  className={`w-full text-left rounded-2xl transition-all flex items-center relative cursor-pointer ${
                    collapsed ? 'p-3 gap-3 md:p-2.5 md:justify-center' : 'p-3 gap-3'
                  } ${
                    isSelected
                      ? 'bg-gradient-to-r from-[#FFEBF3] to-[#FFF0F6] border-2 border-[#FFB8D2] shadow-xs text-[#5B2B3F]'
                      : 'hover:bg-[#FFF9FC] text-[#5B2B3F] border border-transparent hover:border-[#FFE0EC]'
                  } focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E04A86]`}
                  aria-current={isSelected ? 'page' : undefined}
                  aria-label={`${uc.label}: ${uc.desc}`}
                  title={collapsed ? `${uc.label}: ${uc.desc}` : undefined}
                >
                  {/* Active Indicator bar */}
                  {isSelected && (
                    <div className="absolute left-0 top-2 bottom-2 w-1.5 rounded-r-full bg-[#FF6FA5]" />
                  )}

                  <div
                    className={`w-10 h-10 rounded-2xl flex items-center justify-center text-lg shrink-0 transition-transform ${
                      isSelected
                        ? 'bg-white shadow-xs scale-105 border border-[#FFCCD9]'
                        : 'bg-[#FFF5F9] group-hover:scale-105'
                    }`}
                  >
                    {uc.icon}
                  </div>

                  <div className={`min-w-0 flex-1 ${collapsed ? 'md:hidden' : ''}`}>
                    <span className="block font-extrabold text-xs text-[#5B2B3F] truncate">
                      {uc.label}
                    </span>
                    <p className="text-[11px] text-[#8B6275] truncate mt-0.5 leading-tight">
                      {uc.desc}
                    </p>
                  </div>
                </button>

                {/* Floating Tooltip in collapsed mode */}
                {collapsed && (
                  <div className="hidden md:group-hover:flex absolute left-full top-1/2 -translate-y-1/2 ml-3 w-64 px-3 py-2 rounded-lg bg-[#2D1B24] text-white text-xs font-semibold z-50 shadow-xl pointer-events-none flex-col gap-0.5 border border-white/10 animate-fade-in">
                    <span className="font-bold text-[#FFCCE1]">{uc.label}</span>
                    <span className="text-[10px] text-white/70">{uc.desc}</span>
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        <div className={`p-3 border-t border-[#FFE0EC] bg-[#FFFDFE] flex items-center shrink-0 ${collapsed ? 'justify-center' : ''}`}>
          <div className={`flex items-center gap-2 ${collapsed ? 'md:hidden' : ''}`}>
            <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
            <div className="text-[11px] leading-tight">
              <div className="font-bold text-[#5B2B3F]">CozySpeak IELTS</div>
              <div className="text-[10px] text-[#8B6275]">Sẵn sàng học tập 🌸</div>
            </div>
          </div>
          {collapsed && <span className="hidden md:block w-2 h-2 rounded-full bg-emerald-500" />}
        </div>
      </aside>
    </>
  );
};
