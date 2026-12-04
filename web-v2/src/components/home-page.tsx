import React from 'react';
import { PippiMascot } from '@legacy/components/PippiMascot';
import type { UsecaseId } from '@legacy/types/usecases';
import { useAuth } from '@legacy/components/auth/AuthGate';
import { useNav } from '../navigation/use-nav';
import { TONE_STYLES } from '../navigation/tone-styles';
import { FeatureCard } from './feature-card';
import { Sparkle } from './sparkle-decor';

interface HomePageProps {
  onNavigate: (id: UsecaseId) => void;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2';

export const HomePage: React.FC<HomePageProps> = ({ onNavigate }) => {
  const nav = useNav();
  const { role } = useAuth();
  // Learners start with a practice screen, teachers with the review screens.
  const [primary, secondary]: readonly [UsecaseId, UsecaseId | undefined] =
    role === 'teacher' ? ['uc10-reports', undefined] : ['uc03-speaking', 'uc01-placement'];
  return (
    <div className="mx-auto max-w-6xl space-y-10 px-4 py-8 sm:px-6 sm:py-10">
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-blush-50 via-cream-100 to-lavender-50 px-6 py-8 sm:px-10 sm:py-12">
        <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-blush-100/70" />
        <div aria-hidden="true" className="pointer-events-none absolute -bottom-20 left-1/3 h-48 w-48 rounded-full bg-lavender-100/70" />
        {/* Faint polka dots: texture only, kept very light so text contrast is unaffected. */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-40"
          style={{ backgroundImage: 'radial-gradient(var(--color-blush-200) 1.5px, transparent 1.5px)', backgroundSize: '18px 18px' }}
        />
        <Sparkle glyph="✦" className="left-6 top-5 text-lg text-blush-500" />
        <Sparkle glyph="♡" className="bottom-6 right-1/3 text-base text-lavender-300" delayMs={900} />
        <Sparkle glyph="✦" className="right-8 top-1/2 text-sm text-lavender-300" delayMs={1700} />

        <div className="relative flex flex-col-reverse items-center gap-8 md:flex-row md:justify-between">
          <div className="max-w-xl text-center md:text-left">
            <span className="inline-block rounded-full bg-blush-100 px-3 py-1 text-xs font-bold text-blush-700">
              🌸 Luyện thi IELTS
            </span>
            <h1 className="mt-4 font-display text-3xl font-extrabold leading-tight text-ink sm:text-4xl lg:text-5xl">
              Chào bạn, mình là <span className="text-blush-600">Pippi</span>!
            </h1>
            <p className="mt-3 text-base text-ink-soft">Cùng luyện IELTS mỗi ngày nhé.</p>

            <div className="mt-6 flex flex-wrap justify-center gap-3 md:justify-start">
              <button
                type="button"
                onClick={() => onNavigate(primary)}
                className={`rounded-full bg-blush-600 px-6 py-3 text-sm font-bold text-white shadow-[0_4px_14px_rgba(199,60,120,0.25)] transition-colors hover:bg-blush-700 ${FOCUS_RING}`}
              >
                {role === 'teacher' ? nav.byId(primary).label : 'Thi thử Speaking'}
              </button>
              {secondary && (
                <button
                  type="button"
                  onClick={() => onNavigate(secondary)}
                  className={`rounded-full border border-line bg-surface px-6 py-3 text-sm font-bold text-ink transition-colors hover:border-blush-200 hover:bg-blush-50 ${FOCUS_RING}`}
                >
                  {nav.byId(secondary).label}
                </button>
              )}
            </div>

            <p className="mt-5 text-sm font-semibold text-ink-soft">
              {nav.featureCount} chức năng · 4 kỹ năng
            </p>
          </div>

          <div className="relative shrink-0">
            <PippiMascot mood="waving" size={200} />
            <span
              aria-hidden="true"
              className="absolute -left-4 -top-2 rounded-2xl rounded-br-sm border border-blush-200 bg-surface px-3 py-1.5 text-sm font-bold text-ink shadow-[0_2px_12px_rgba(69,48,63,0.08)]"
            >
              Hi! 🌸
            </span>
          </div>
        </div>
      </section>

      {nav.sections.map(({ title, tone, items }, index) => (
        <section key={title} aria-labelledby={`home-section-${index}`}>
          <h2 id={`home-section-${index}`} className="mb-5 flex items-center gap-2 font-display text-2xl font-extrabold text-ink">
            <span aria-hidden="true" className={`text-lg ${TONE_STYLES[tone].marker}`}>✦</span>
            {title}
          </h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => (
              <FeatureCard key={item.id} item={item} tone={tone} onOpen={() => onNavigate(item.id)} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
};
