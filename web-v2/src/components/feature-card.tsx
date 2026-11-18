import React from 'react';
import { ChevronRight } from 'lucide-react';
import type { NavItem, Tone } from '../navigation/nav-items';
import { TONE_STYLES } from '../navigation/tone-styles';

interface FeatureCardProps {
  item: NavItem;
  tone: Tone;
  onOpen: () => void;
}

// The whole card is one button so keyboard and screen-reader users get a single stop per feature.
// Below sm it collapses into a compact row (icon · name · chevron) so the home page stays short on phones.
export const FeatureCard: React.FC<FeatureCardProps> = ({ item, tone, onOpen }) => {
  const Icon = item.icon;
  const styles = TONE_STYLES[tone];
  return (
    <button
      type="button"
      onClick={onOpen}
      className="group flex w-full items-center gap-4 rounded-3xl border border-line bg-surface p-4 text-left shadow-[0_2px_12px_rgba(74,58,64,0.06)] transition-all hover:border-blush-200 hover:shadow-[0_8px_24px_rgba(199,60,120,0.10)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2 motion-safe:hover:-translate-y-0.5 sm:flex-col sm:items-start sm:p-5"
    >
      <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-full ${styles.bubble}`}>
        <Icon className="h-6 w-6" aria-hidden="true" />
      </span>
      <span className="flex min-w-0 flex-1 flex-col items-start gap-1.5 sm:flex-none sm:gap-2">
        <span className="font-display text-lg font-bold text-ink">{item.label}</span>
        {item.badge && (
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${styles.chip}`}>{item.badge}</span>
        )}
      </span>
      <span className="mt-auto hidden text-sm font-bold text-blush-600 group-hover:text-blush-700 sm:inline">Vào học →</span>
      <ChevronRight className="h-5 w-5 shrink-0 text-blush-600 sm:hidden" aria-hidden="true" />
    </button>
  );
};
