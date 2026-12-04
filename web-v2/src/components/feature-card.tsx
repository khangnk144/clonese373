import React from 'react';
import { ChevronRight } from 'lucide-react';
import type { NavItem } from '../navigation/nav-items';

interface FeatureCardProps {
  item: NavItem;
  /** One plain sentence under the name. */
  description: string;
  onOpen: () => void;
}

// The whole card is one button so keyboard and screen-reader users get a single stop per feature.
// Every card has the same icon colour: the colour carries no meaning here, so varying it only adds noise.
export const FeatureCard: React.FC<FeatureCardProps> = ({ item, description, onOpen }) => {
  const Icon = item.icon;
  return (
    <button
      type="button"
      onClick={onOpen}
      className="group flex h-full w-full items-start gap-3 rounded-2xl border border-line bg-surface p-4 text-left transition-colors hover:border-blush-200 hover:bg-blush-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2"
    >
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blush-50 text-blush-600 group-hover:bg-surface">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block font-semibold text-ink">{item.label}</span>
        <span className="mt-0.5 block text-sm leading-snug text-ink-soft">{description}</span>
      </span>
      <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-ink-soft group-hover:text-blush-600" aria-hidden="true" />
    </button>
  );
};
