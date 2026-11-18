import React from 'react';
import { Repeat2 } from 'lucide-react';
import type { SrsCard } from '@legacy/types';
import { SpeakButton } from './speak-button';
import { isNewCard } from './vocab-shared';

interface FlipCardProps {
  card: SrsCard;
  flipped: boolean;
  onFlip: () => void;
}

// 3D flip only under motion-safe; with reduced motion the faces simply swap. The face that is not
// showing is aria-hidden so screen readers only meet the visible side.
export const FlipCard: React.FC<FlipCardProps> = ({ card, flipped, onFlip }) => {
  const face =
    'absolute inset-0 flex flex-col overflow-y-auto rounded-3xl border border-line bg-surface p-6 [backface-visibility:hidden]';
  return (
    <div className="relative min-h-[300px] [perspective:1200px] sm:min-h-[360px]">
      <div
        className={`relative min-h-[300px] transition-transform sm:min-h-[360px] duration-500 [transform-style:preserve-3d] ${
          flipped ? 'motion-safe:[transform:rotateY(180deg)]' : ''
        }`}
      >
        <div
          aria-hidden={flipped}
          onClick={onFlip}
          className={`${face} cursor-pointer items-center justify-center gap-4 shadow-[0_2px_12px_rgba(74,58,64,0.06)] ${
            flipped ? 'motion-reduce:hidden' : ''
          }`}
        >
          {isNewCard(card) && <NewPill />}
          <p className="break-words text-center font-display text-4xl font-bold text-ink sm:text-5xl">{card.word}</p>
          <SpeakButton word={card.word} size="lg" tabIndex={flipped ? -1 : 0} />
        </div>
        <div
          aria-hidden={!flipped}
          onClick={onFlip}
          // pt-12 / pb-16 keep text clear of the "Từ mới" pill (top-right) and the flip button (bottom-right).
          className={`${face} cursor-pointer gap-3 pb-16 pt-12 text-left shadow-[0_2px_12px_rgba(74,58,64,0.06)] motion-safe:[transform:rotateY(180deg)] ${
            flipped ? '' : 'motion-reduce:hidden'
          }`}
        >
          {isNewCard(card) && <NewPill />}
          <p className="text-base text-ink">
            <span className="font-semibold">Định nghĩa:</span> {card.meaning}
          </p>
          {card.example && (
            <p className="text-base text-ink">
              <span className="font-semibold">Ví dụ:</span>
              <span className="mt-0.5 flex gap-2">
                <span aria-hidden="true">•</span>
                <span>{card.example}</span>
              </span>
            </p>
          )}
          {card.collocations.length > 0 && (
            <ul className="flex flex-wrap gap-2" aria-label="Cụm từ thường gặp">
              {card.collocations.map((c) => (
                <li key={c} className="rounded-full border border-lavender-200 bg-lavender-50 px-3 py-1 text-xs font-semibold text-lavender-600">
                  {c}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      <button
        type="button"
        onClick={onFlip}
        aria-label={flipped ? 'Lật về mặt từ' : 'Lật xem định nghĩa'}
        className="absolute bottom-4 right-4 flex h-10 w-10 items-center justify-center rounded-full bg-cream-100 text-ink-soft hover:bg-cream-200"
      >
        <Repeat2 className="h-5 w-5" aria-hidden="true" />
      </button>
    </div>
  );
};

const NewPill: React.FC = () => (
  <span className="absolute right-4 top-4 rounded-full border border-peach-200 bg-peach-50 px-3 py-0.5 text-xs font-semibold text-peach-700">
    Từ mới
  </span>
);
