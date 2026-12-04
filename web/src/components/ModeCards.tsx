import React from 'react';
import { ArrowRight, Clock, Layers, MessageCircle, MessagesSquare, StickyNote } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { Mode } from '../types';

interface ModeInfo {
  mode: Mode;
  Icon: LucideIcon;
  title: string;
  duration: string;
  description: string;
  meta: string;
}

const MODES: ModeInfo[] = [
  {
    mode: 'full',
    Icon: Layers,
    title: 'Full Test',
    duration: '11–14 phút',
    description: 'Đủ cả 3 phần. Giám khảo hỏi từng câu; câu hỏi Part 3 được tạo dựa trên câu trả lời của bạn.',
    meta: 'Part 1, Part 2 và 4 câu Part 3',
  },
  {
    mode: 'part1',
    Icon: MessageCircle,
    title: 'Part 1 · Làm quen',
    duration: '4–5 phút',
    description: 'Rèn phản xạ trả lời tự nhiên về sở thích, bản thân, công việc và thói quen hàng ngày.',
    meta: 'Toàn bộ câu Part 1 · 2–4 câu mỗi lượt',
  },
  {
    mode: 'part2',
    Icon: StickyNote,
    title: 'Part 2 · Cue card',
    duration: '3–4 phút',
    description: 'Một chủ đề trên cue card: 1 phút chuẩn bị, sau đó viết câu trả lời như một bài nói 1–2 phút.',
    meta: '1 chủ đề · chuẩn bị đúng 60 giây',
  },
  {
    mode: 'part3',
    Icon: MessagesSquare,
    title: 'Part 3 · Đào sâu',
    duration: '4–5 phút',
    description: 'Thảo luận mở rộng: câu đầu lấy từ bộ đề, các câu sau được tạo dựa trên câu trả lời trước của bạn.',
    meta: '4 câu hỏi · không xem trước câu sau',
  },
];

interface ModeCardsProps {
  disabled: boolean;
  onStart: (mode: Mode) => void;
}

export const ModeCards: React.FC<ModeCardsProps> = ({ disabled, onStart }) => (
  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
    {MODES.map(({ mode, Icon, title, duration, description, meta }) => (
      <button
        key={mode}
        type="button"
        onClick={() => onStart(mode)}
        disabled={disabled}
        className="group flex flex-col gap-3 rounded-2xl border border-[#F3E3E3] bg-white p-5 text-left transition-colors hover:border-[#C73C78] hover:bg-[#FFF5F8] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C73C78] disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:border-[#F3E3E3] disabled:hover:bg-white cursor-pointer"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-[#FFF5F8] text-[#C73C78] group-hover:bg-white">
            <Icon className="h-5 w-5" aria-hidden="true" />
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF5F8] px-2.5 py-1 text-xs font-medium tabular-nums text-[#75606F] group-hover:bg-white">
            <Clock className="h-3 w-3" aria-hidden="true" />
            {duration}
          </span>
        </div>
        <h3 className="text-base font-semibold text-[#45303F]">{title}</h3>
        <p className="text-sm leading-relaxed text-[#75606F]">{description}</p>
        <p className="mt-auto md:min-h-[3.75rem] border-t border-[#F3E3E3] pt-3 text-xs text-[#75606F] group-hover:border-[#F5B3CB]">{meta}</p>
        <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#C73C78]">
          Bắt đầu
          <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
        </span>
      </button>
    ))}
  </div>
);
