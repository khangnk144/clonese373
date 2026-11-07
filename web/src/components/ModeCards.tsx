import React from 'react';
import type { Mode } from '../types';

interface ModeInfo {
  mode: Mode;
  icon: string;
  title: string;
  badge: string;
  badgeClass: string;
  description: string;
  count: string;
  hint: string;
}

const MODES: ModeInfo[] = [
  {
    mode: 'full',
    icon: '🌸',
    title: 'Full Test',
    badge: '11–14 phút',
    badgeClass: 'bg-[#FFE5B4]/60 text-[#8F4E00]',
    description: 'Đầy đủ cả 3 phần thi. Giám khảo hỏi từng câu một, Part 3 do agent sinh từ câu trả lời của bạn.',
    count: 'Theo bộ đề + 4 câu Part 3',
    hint: 'Part 1 · Part 2 (Cue card) · Part 3 (4 câu)',
  },
  {
    mode: 'part1',
    icon: '💬',
    title: 'Part 1 (Làm quen)',
    badge: '4–5 phút',
    badgeClass: 'bg-[#E8F5E9] text-[#2E7D32]',
    description: 'Rèn phản xạ trả lời tự nhiên về sở thích, bản thân, công việc và thói quen hàng ngày.',
    count: 'Toàn bộ câu Part 1 của bộ đề',
    hint: 'Câu hỏi ngắn gọn · Trả lời từ 2–4 câu',
  },
  {
    mode: 'part2',
    icon: '🗂️',
    title: 'Part 2 (Cue Card)',
    badge: '3–4 phút',
    badgeClass: 'bg-[#EDE7F6] text-[#512DA8]',
    description: 'Độc thoại chủ đề với 60 giây chuẩn bị do máy chủ kiểm soát, sau đó nói/viết 1–2 phút.',
    count: '1 chủ đề độc thoại',
    hint: 'Chuẩn bị 60 giây bắt buộc',
  },
  {
    mode: 'part3',
    icon: '✨',
    title: 'Part 3 (Đào sâu)',
    badge: '4–5 phút',
    badgeClass: 'bg-[#E0F7FA] text-[#006064]',
    description: 'Thảo luận trừu tượng: câu 1 từ bộ đề, các câu sau do agent sinh từ câu trả lời trước của bạn.',
    count: '4 câu hỏi đào sâu',
    hint: 'Không xem trước được câu hỏi tiếp theo',
  },
];

interface ModeCardsProps {
  disabled: boolean;
  onStart: (mode: Mode) => void;
}

export const ModeCards: React.FC<ModeCardsProps> = ({ disabled, onStart }) => (
  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
    {MODES.map((m) => (
      <div
        key={m.mode}
        className="stationery-card rounded-2xl p-5 bg-white border border-[#FFE0EC] hover:border-[#FF6FA5] transition-all flex flex-col justify-between shadow-xs hover:shadow-md group"
      >
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="w-10 h-10 rounded-2xl bg-[#FFEBF3] flex items-center justify-center text-xl group-hover:scale-110 transition-transform">
              {m.icon}
            </span>
            <span className={`px-2 py-0.5 rounded-full font-semibold text-[10px] ${m.badgeClass}`}>
              {m.badge}
            </span>
          </div>
          <h3 className="font-extrabold text-base text-[#5B2B3F] group-hover:text-[#E04A86] transition-colors">
            {m.title}
          </h3>
          <p className="text-xs text-[#8B6275] leading-relaxed">{m.description}</p>
          <div className="bg-[#FFF9FC] border border-[#FFE6F0] rounded-xl p-3 text-xs space-y-1">
            <div className="flex justify-between text-[#8B6275]">
              <span>Số lượng câu:</span>
              <span className="font-bold text-[#5B2B3F] text-right">{m.count}</span>
            </div>
            <div className="text-[11px] text-[#8B6275]/80">{m.hint}</div>
          </div>
        </div>

        <button
          onClick={() => onStart(m.mode)}
          disabled={disabled}
          className="mt-5 w-full py-2.5 px-4 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-bold transition-all flex items-center justify-center gap-2 shadow-xs group-hover:shadow-md cursor-pointer"
        >
          <span>🎤 Bắt đầu làm bài</span>
        </button>
      </div>
    ))}
  </div>
);
