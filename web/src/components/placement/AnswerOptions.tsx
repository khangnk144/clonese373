import React, { useRef } from 'react';

interface Props {
  options: string[];
  value: number | null;
  disabled: boolean;
  label: string;
  onChange: (index: number) => void;
}

/** Bank options may already carry an "A. " prefix; show it as the badge and the rest as text. */
function splitOption(option: string, index: number): { letter: string; text: string } {
  const m = /^([A-Z])[.)]\s+([\s\S]+)$/.exec(option);
  return m ? { letter: m[1], text: m[2] } : { letter: String.fromCharCode(65 + index), text: option };
}

export const AnswerOptions: React.FC<Props> = ({ options, value, disabled, label, onChange }) => {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const focusable = value ?? 0;

  const onKeyDown = (e: React.KeyboardEvent) => {
    const step = e.key === 'ArrowDown' || e.key === 'ArrowRight' ? 1 : e.key === 'ArrowUp' || e.key === 'ArrowLeft' ? -1 : 0;
    if (!step || disabled) return;
    e.preventDefault();
    const next = (focusable + step + options.length) % options.length;
    onChange(next);
    refs.current[next]?.focus();
  };

  return (
    <div className="uc01-options" role="radiogroup" aria-label={label} onKeyDown={onKeyDown}>
      {options.map((opt, i) => {
        const { letter, text } = splitOption(opt, i);
        const selected = value === i;
        return (
          <button
            key={i}
            ref={(el) => {
              refs.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            tabIndex={i === focusable ? 0 : -1}
            disabled={disabled}
            className={`uc01-option${selected ? ' is-selected' : ''}`}
            onClick={() => onChange(i)}
          >
            <span className="uc01-option-letter" aria-hidden="true">
              {letter}
            </span>
            <span className="uc01-option-text">{text}</span>
          </button>
        );
      })}
    </div>
  );
};
