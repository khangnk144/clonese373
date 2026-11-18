import React from 'react';
import { Trash2 } from 'lucide-react';
import type { SrsCard } from '@legacy/types';
import { SpeakButton } from './speak-button';
import { isNewCard } from './vocab-shared';

interface WordCardProps {
  card: SrsCard;
  onDelete?: (card: SrsCard) => void;
}

export const WordCard: React.FC<WordCardProps> = ({ card, onDelete }) => (
  <article className="rounded-3xl border border-line bg-surface p-5 shadow-[0_2px_12px_rgba(74,58,64,0.06)]">
    <div className="flex items-center gap-3">
      <h3 className="font-display text-xl font-bold text-ink">{card.word}</h3>
      <SpeakButton word={card.word} />
      {isNewCard(card) && (
        <span className="rounded-full border border-peach-200 bg-peach-50 px-2.5 py-0.5 text-xs font-semibold text-peach-700">
          Từ mới
        </span>
      )}
    </div>
    <p className="mt-3 text-sm text-ink">
      <span className="font-semibold">Định nghĩa:</span> {card.meaning}
    </p>
    {card.example && (
      <p className="mt-1.5 text-sm text-ink">
        <span className="font-semibold">Ví dụ:</span>
        <span className="mt-0.5 flex gap-2">
          <span aria-hidden="true">•</span>
          <span>{card.example}</span>
        </span>
      </p>
    )}
    {card.collocations.length > 0 && (
      <ul className="mt-3 flex flex-wrap gap-2" aria-label="Cụm từ thường gặp">
        {card.collocations.map((c) => (
          <li key={c} className="rounded-full border border-lavender-200 bg-lavender-50 px-3 py-1 text-xs font-semibold text-lavender-600">
            {c}
          </li>
        ))}
      </ul>
    )}
    <div className="mt-4 flex items-center justify-between gap-3">
      <span className="text-xs text-ink-soft">Ôn tiếp {card.due_date}</span>
      {onDelete && (
        <button
          type="button"
          onClick={() => onDelete(card)}
          className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold text-red-700 hover:bg-red-50"
        >
          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          Xoá
        </button>
      )}
    </div>
  </article>
);
