import React from 'react';

interface SparkleProps {
  glyph: '✦' | '♡';
  /** Position + colour classes (decorative colours only, never used for text). */
  className: string;
  /** Delay so sparkles don't pulse in unison. */
  delayMs?: number;
}

// Purely decorative; reduced-motion users get a static glyph.
export const Sparkle: React.FC<SparkleProps> = ({ glyph, className, delayMs = 0 }) => (
  <span
    aria-hidden="true"
    style={{ animationDelay: `${delayMs}ms` }}
    className={`pointer-events-none absolute select-none motion-safe:animate-[pulse_3s_ease-in-out_infinite] ${className}`}
  >
    {glyph}
  </span>
);
