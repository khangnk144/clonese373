import React, { useEffect, useRef, useState } from 'react';
import { PlacementOverlay } from './PlacementOverlay';

const STEPS = ['5', '4', '3', '2', '1', 'GO'] as const;
const STEP_MS = 1000;
const GO_MS = 500;

interface Props {
  onDone: () => void;
}

/** Presentational 5 → 1 → GO; shown only after the server confirmed a fresh attempt. */
export const PlacementCountdown: React.FC<Props> = ({ onDone }) => {
  const [index, setIndex] = useState(0);
  const done = useRef(onDone);
  done.current = onDone;

  useEffect(() => {
    const isGo = index === STEPS.length - 1;
    const id = window.setTimeout(() => (isGo ? done.current() : setIndex(index + 1)), isGo ? GO_MS : STEP_MS);
    return () => window.clearTimeout(id);
  }, [index]);

  return (
    <PlacementOverlay className="uc01-countdown">
      <div className="uc01-count-bg" aria-hidden="true">
        <span className="uc01-ring uc01-ring-0" />
        <span className="uc01-ring uc01-ring-1" />
        <span className="uc01-ring uc01-ring-2" />
        <span className="uc01-dot uc01-dot-1" />
        <span className="uc01-dot uc01-dot-2" />
        <span className="uc01-dot uc01-dot-3" />
        <span className="uc01-dot uc01-dot-4" />
      </div>
      <p className="uc01-count-label">Bài test sẽ bắt đầu trong</p>
      <div className="uc01-count-number" role="status" aria-live="polite">
        <span key={STEPS[index]} className="uc01-pop">
          {STEPS[index]}
        </span>
      </div>
    </PlacementOverlay>
  );
};
