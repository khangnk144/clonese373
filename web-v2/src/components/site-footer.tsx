import React from 'react';
import type { UsecaseId } from '@legacy/types/usecases';
import { useNav } from '../navigation/use-nav';

interface SiteFooterProps {
  busy: boolean;
  onNavigate: (id: UsecaseId) => void;
}

export const SiteFooter: React.FC<SiteFooterProps> = ({ busy, onNavigate }) => {
  const { sections } = useNav();
  return (
    <footer className="border-t-2 border-dotted border-blush-200 bg-cream-100">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:grid-cols-2 sm:px-6 lg:grid-cols-5">
        <div>
          <div className="flex items-center gap-2.5">
            <span aria-hidden="true" className="flex h-9 w-9 items-center justify-center rounded-full bg-blush-100 text-lg">
              🎀
            </span>
            <span className="font-display text-lg font-extrabold text-ink">CozySpeak</span>
          </div>
          <p className="mt-3 text-sm text-ink-soft">Nhóm 38 · SE373</p>
        </div>
        {sections.map(({ title, items }) => (
          <div key={title}>
            <h2 className="font-display text-base font-bold text-ink">{title}</h2>
            <ul className="mt-3 space-y-2">
              {items.map(({ id, label }) => (
                <li key={id}>
                  <button
                    type="button"
                    onClick={() => onNavigate(id)}
                    disabled={busy}
                    className="rounded text-sm text-ink-soft transition-colors hover:text-blush-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {label}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-line">
        <p className="mx-auto max-w-6xl px-4 pb-1 pt-4 text-xs text-ink-soft sm:px-6">
          CozySpeak là dự án học tập, không phải sản phẩm chính thức của IELTS. Mọi band là điểm ước lượng do AI chấm, chỉ
          dùng để luyện tập.
        </p>
        <p className="mx-auto max-w-6xl px-4 pb-5 text-xs text-ink-soft sm:px-6">Made with ♡ by Nhóm 38</p>
      </div>
    </footer>
  );
};
