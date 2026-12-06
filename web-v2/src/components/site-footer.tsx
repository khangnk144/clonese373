import React from 'react';
import { ArrowRight, Heart } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';
import { useNav } from '../navigation/use-nav';

interface SiteFooterProps {
  busy: boolean;
  onNavigate: (id: UsecaseId) => void;
}

const footerBanner = new URL('../assets/footer-banner.jpg', import.meta.url).href;
const footerLinkClass =
  'text-left text-sm text-ink-soft transition-colors hover:text-blush-600 disabled:cursor-not-allowed disabled:opacity-50';

export const SiteFooter: React.FC<SiteFooterProps> = ({ busy, onNavigate }) => {
  const nav = useNav();
  const links = nav.groups.filter((group) => group.id !== 'home').flatMap((group) => group.items);

  return (
    <footer className="border-t border-line bg-surface">
      <div className="border-b border-line bg-page">
        <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
          <button
            type="button"
            onClick={() => onNavigate('home')}
            disabled={busy}
            aria-label="Khám phá CozySpeak"
            className="group relative mx-auto flex h-28 w-full max-w-4xl items-center justify-end overflow-hidden rounded-xl text-right disabled:cursor-not-allowed disabled:opacity-60"
          >
            <img
              src={footerBanner}
              alt=""
              aria-hidden="true"
              loading="lazy"
              decoding="async"
              className="absolute inset-0 h-full w-full object-cover object-[center_62%] transition-transform duration-300 group-hover:scale-[1.02]"
            />
            <span
              aria-hidden="true"
              className="absolute inset-0 bg-linear-to-r from-black/15 via-black/35 to-black/75"
            />
            <span className="relative mr-5 flex max-w-[75%] flex-col items-end text-white sm:mr-8">
              <span className="font-display text-lg font-extrabold leading-tight sm:text-2xl">
                Luyện IELTS theo cách của bạn
              </span>
              <span className="mt-1 text-xs text-white/90 sm:text-sm">
                Luyện tập, nhận phản hồi và theo dõi tiến bộ cùng CozySpeak
              </span>
              <span className="mt-2 inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 text-xs font-bold text-ink transition-colors group-hover:bg-blush-100">
                Khám phá ngay <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
            </span>
          </button>
        </div>
      </div>

      <div className="mx-auto grid max-w-6xl grid-cols-2 gap-x-6 gap-y-8 px-4 py-8 sm:grid-cols-4 sm:px-6">
        <div className="col-span-2 sm:col-span-1">
          <div className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="flex h-8 w-8 items-center justify-center rounded-full bg-blush-100 text-blush-600"
            >
              <Heart className="h-4 w-4" />
            </span>
            <span className="font-display text-lg font-extrabold text-ink">CozySpeak</span>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-ink-soft">
            Không gian luyện tập IELTS thân thiện, giúp bạn học đều và tự tin hơn mỗi ngày.
          </p>
        </div>

        <div>
          <h2 className="mb-3 text-sm font-bold text-ink">Về CozySpeak</h2>
          <button
            type="button"
            onClick={() => onNavigate('home')}
            disabled={busy}
            className={footerLinkClass}
          >
            Trang chủ
          </button>
          <p className="mt-2 text-sm text-ink-soft">Nhóm 38 · SE373</p>
        </div>

        <div>
          <h2 className="mb-3 text-sm font-bold text-ink">Chức năng</h2>
          <ul className="space-y-2">
            {links.map((item) => (
              <li key={`${item.id}-${item.label}`}>
                <button
                  type="button"
                  onClick={() => onNavigate(item.id)}
                  disabled={busy}
                  className={footerLinkClass}
                >
                  {item.label}
                </button>
              </li>
            ))}
          </ul>
        </div>

        <div className="col-span-2 sm:col-span-1">
          <h2 className="mb-3 text-sm font-bold text-ink">Lưu ý</h2>
          <p className="text-sm leading-relaxed text-ink-soft">
            CozySpeak là dự án học tập, không phải sản phẩm chính thức của IELTS. Band do AI ước lượng và chỉ dùng để
            luyện tập.
          </p>
        </div>
      </div>

      <div className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-4 py-4 text-xs text-ink-soft sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <span>© {new Date().getFullYear()} CozySpeak · Nhóm 38 · SE373</span>
          <span>Được xây dựng cho hành trình học tập của bạn.</span>
        </div>
      </div>
    </footer>
  );
};
