import React from 'react';
import { Heart } from 'lucide-react';

export const SiteFooter: React.FC = () => (
  <footer className="border-t border-line bg-page">
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
      <div className="flex items-center gap-2.5">
        <span aria-hidden="true" className="flex h-8 w-8 items-center justify-center rounded-full bg-blush-100 text-blush-600">
          <Heart className="h-4 w-4" />
        </span>
        <span className="font-display text-lg font-extrabold text-ink">CozySpeak</span>
        <span className="text-sm text-ink-soft">· Nhóm 38 · SE373</span>
      </div>
      <p className="mt-3 text-xs text-ink-soft">
        CozySpeak là dự án học tập, không phải sản phẩm chính thức của IELTS. Mọi band là điểm ước lượng do AI chấm, chỉ
        dùng để luyện tập.
      </p>
    </div>
  </footer>
);
