import React, { useEffect, useRef } from 'react';
import type { PlacementItem } from '../../types/placement';
import { countWords } from './placementLabels';

interface Props {
  item: PlacementItem;
  value: string;
  disabled: boolean;
  onChange: (text: string) => void;
}

const MAX_CHARS = 3000;

export const ShortWritingEditor: React.FC<Props> = ({ item, value, disabled, onChange }) => {
  const heading = useRef<HTMLHeadingElement>(null);
  const min = item.min_words ?? 100;
  const max = item.max_words ?? 150;
  const words = countWords(value);
  const warning = words === 0 ? '' : words < min ? `Bài viết đang ngắn hơn ${min} từ gợi ý.` : words > max ? `Bài viết đang dài hơn ${max} từ gợi ý.` : '';

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, []);

  return (
    <div className="uc01-question">
      <div className="uc01-meta">
        <span className="uc01-badge">Writing · 1 bài viết ngắn</span>
      </div>
      <h2 ref={heading} tabIndex={-1} className="uc01-instruction">
        Write a short response of {min}–{max} words to the following question.
      </h2>
      <hr className="uc01-divider" />
      <p className="uc01-prompt uc01-prompt-box" lang="en">
        {item.prompt}
      </p>
      <textarea
        className="uc01-textarea uc01-textarea-writing"
        lang="en"
        value={value}
        disabled={disabled}
        maxLength={MAX_CHARS}
        spellCheck={false}
        autoComplete="off"
        autoCorrect="off"
        autoCapitalize="off"
        placeholder="Write your response here…"
        aria-label="Bài viết Writing"
        onChange={(e) => onChange(e.target.value)}
      />
      <div className="uc01-count-row">
        <span className={`uc01-wordcount${warning ? ' is-warn' : ''}`}>
          {words} / {min}–{max} từ
        </span>
        <span className="uc01-hint">Số từ tham khảo; máy chủ sẽ đếm lại khi nộp.</span>
      </div>
      <p className="uc01-warn-line" role="status">
        {warning}
      </p>
    </div>
  );
};
