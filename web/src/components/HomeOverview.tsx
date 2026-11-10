import React from 'react';
import { BarChart3, BrainCircuit, Clock3, Mic, PenTool, Scale, Target } from 'lucide-react';
import { PippiMascot } from './PippiMascot';

const FEATURES = [
  {
    title: 'Speaking Mock Test',
    description: 'Luyện nói theo cấu trúc ba phần của bài thi IELTS Speaking.',
    icon: Mic,
  },
  {
    title: 'Kiểm Tra Trình Độ',
    description: 'Khám phá mức độ hiện tại qua các kỹ năng IELTS.',
    icon: Target,
  },
  {
    title: 'Chấm Writing Task 1 & 2',
    description: 'Xem nhận xét và dẫn chứng cho bài viết IELTS.',
    icon: PenTool,
  },
  {
    title: 'Ôn Luyện Từ Vựng',
    description: 'Ôn lại từ vựng học thuật qua các thẻ ghi nhớ.',
    icon: BrainCircuit,
  },
  {
    title: 'Hội Đồng Giám Khảo',
    description: 'Tham khảo góc nhìn từ nhiều giám khảo.',
    icon: Scale,
  },
  {
    title: 'Thi Toàn Diện',
    description: 'Tìm hiểu trải nghiệm thi thử đủ bốn kỹ năng.',
    icon: Clock3,
  },
  {
    title: 'Báo Cáo & Nhận Xét',
    description: 'Theo dõi tiến độ học tập và các nhận xét.',
    icon: BarChart3,
  },
];

export const HomeOverview: React.FC = () => (
  <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-8 animate-fade-in">
    <section className="stationery-card rounded-3xl p-6 sm:p-8 relative overflow-hidden bg-linear-to-r from-[#FFF5F9] via-[#FFEBF3] to-[#FFF0F5] border border-[#FFE0EC]">
      <div className="absolute -top-12 -right-12 w-48 h-48 rounded-full bg-[#FFD6E5]/40 blur-2xl pointer-events-none" />
      <div className="absolute -bottom-12 -left-12 w-48 h-48 rounded-full bg-[#FFE5B4]/30 blur-2xl pointer-events-none" />
      <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-6">
        <div className="space-y-3 text-center md:text-left max-w-2xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/80 border border-[#FFCCD9] text-xs font-semibold text-[#E04A86] shadow-xs">
            <span>🌸</span>
            <span>Không gian luyện thi IELTS</span>
          </div>
          <h1 className="text-2xl sm:text-3xl lg:text-4xl font-extrabold text-[#5B2B3F] tracking-tight">
            Chào mừng bạn đến với <span className="text-[#E04A86]">CozySpeak</span>! 🎀
          </h1>
          <p className="text-sm sm:text-base text-[#8B6275] leading-relaxed">
            CozySpeak tập hợp các khu vực luyện tập, nội dung minh họa và báo cáo để bạn khám phá
            nhiều kỹ năng IELTS trong một không gian học tập thân thiện.
          </p>
          <div className="flex flex-wrap items-center justify-center md:justify-start gap-4 pt-1 text-xs text-[#8B6275]">
            <span className="flex items-center gap-1.5 font-medium">
              ✓ Luyện tập nhiều kỹ năng
            </span>
            <span className="flex items-center gap-1.5 font-medium">
              ✓ Tham khảo nhận xét và ví dụ
            </span>
            <span className="flex items-center gap-1.5 font-medium">
              ✓ Khám phá báo cáo học tập
            </span>
          </div>
        </div>
        <div className="shrink-0 flex flex-col items-center">
          <div className="relative">
            <PippiMascot mood="waving" size={145} />
            <div
              className="absolute -top-2 -right-6 bg-white/95 border border-[#FFE0EC] rounded-2xl px-3 py-1.5 shadow-sm text-[11px] font-bold text-[#E04A86] whitespace-nowrap animate-bounce"
              style={{ animationDuration: '3s' }}
            >
              Hi, I'm Pippi! 🌸
            </div>
          </div>
        </div>
      </div>
    </section>

    <section className="space-y-4" aria-labelledby="feature-overview-title">
      <div>
        <h2 id="feature-overview-title" className="text-lg font-bold text-[#5B2B3F]">
          Tổng quan chức năng
        </h2>
        <p className="text-sm text-[#8B6275] mt-1">
          Các khu vực luyện tập và theo dõi có trong CozySpeak.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
        {FEATURES.map(({ title, description, icon: Icon }) => (
          <article
            key={title}
            className="min-w-0 flex items-start gap-3 p-4 bg-white border border-[#FFE0EC] rounded-xl"
          >
            <span className="w-10 h-10 shrink-0 rounded-lg bg-[#FFF0F5] text-[#E04A86] flex items-center justify-center">
              <Icon className="w-5 h-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <h3 className="font-bold text-sm text-[#5B2B3F]">{title}</h3>
              <p className="mt-1 text-xs text-[#8B6275] leading-relaxed">{description}</p>
            </div>
          </article>
        ))}
      </div>
    </section>
  </div>
);