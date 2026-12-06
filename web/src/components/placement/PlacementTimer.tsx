import React, { useEffect, useRef, useState } from 'react';
import { Clock } from 'lucide-react';
import { fmtClock } from './placementLabels';

interface Props {
  /** Epoch ms when the suggested time ends, derived from server_time/started_at. Advisory only. */
  deadlineMs: number | null;
  onTimeUp: () => void;
}

const WARN_SECONDS = 120;

export const PlacementTimer: React.FC<Props> = ({ deadlineMs, onTimeUp }) => {
  const [now, setNow] = useState(() => Date.now());
  const fired = useRef(false);
  const cb = useRef(onTimeUp);
  cb.current = onTimeUp;

  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const remaining = deadlineMs === null ? null : Math.ceil((deadlineMs - now) / 1000);

  useEffect(() => {
    if (remaining !== null && remaining <= 0 && !fired.current) {
      fired.current = true;
      cb.current();
    }
  }, [remaining]);

  if (remaining === null) return null;
  const warn = remaining <= WARN_SECONDS;
  return (
    <>
      <div className={`uc01-timer${warn ? ' is-warn' : ''}`} role="timer" aria-live="off" aria-label="Thời gian gợi ý còn lại">
        <Clock size={16} aria-hidden="true" />
        <span>{fmtClock(remaining)}</span>
      </div>
      {/* Announced once when the warning starts, never per second. */}
      <span className="uc01-sr" role="status">
        {warn ? 'Còn không quá 2 phút theo thời gian gợi ý.' : ''}
      </span>
    </>
  );
};
