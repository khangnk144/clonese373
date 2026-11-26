import React, { useEffect, useRef } from 'react';
import { GraduationCap, X } from 'lucide-react';
import { PlacementOverlay } from './PlacementOverlay';
import { PlacementTimer } from './PlacementTimer';

interface Props {
  deadlineMs: number | null;
  onExit: () => void;
  onTimeUp: () => void;
  /** Changes whenever the learner moves to another item: scrolls the card area back to the top. */
  focusKey: string;
  /** Reading with a passage: the card fills the stage and its two panels scroll on their own (from 1024px). */
  split?: boolean;
  /** Live status strip between the scroll area and the footer, so it never covers question content. */
  status: React.ReactNode;
  footer: React.ReactNode;
  children: React.ReactNode;
}

export const PlacementExamShell: React.FC<Props> = ({ deadlineMs, onExit, onTimeUp, focusKey, split = false, status, footer, children }) => {
  const mainRef = useRef<HTMLElement>(null);

  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0 });
  }, [focusKey]);

  return (
    <PlacementOverlay className="uc01-shell">
      <header className="uc01-header">
        <button type="button" className="uc01-exit" onClick={onExit}>
          <X size={18} aria-hidden="true" />
          Thoát
        </button>
        <h1 className="uc01-header-title">
          <span className="uc01-header-mark" aria-hidden="true">
            <GraduationCap size={18} />
          </span>
          <span className="uc01-title-long">IELTS Adaptive Placement Test</span>
          <span className="uc01-title-short">Kiểm tra đầu vào</span>
        </h1>
        <div className="uc01-header-right">
          <PlacementTimer deadlineMs={deadlineMs} onTimeUp={onTimeUp} />
        </div>
      </header>
      <main ref={mainRef} className={`uc01-stage${split ? ' is-split' : ''}`}>
        <div className="uc01-stack">
          <div className="uc01-card">{children}</div>
        </div>
      </main>
      {status}
      {footer}
    </PlacementOverlay>
  );
};
