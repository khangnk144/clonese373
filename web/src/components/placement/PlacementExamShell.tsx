import React, { useEffect, useRef } from 'react';
import { GraduationCap, Maximize, Minimize, Minus, Plus, X } from 'lucide-react';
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
  zoomPercent?: number;
  onZoomChange?: (percent: number) => void;
  showZoomControls?: boolean;
  fullscreenError?: string | null;
  isFullscreen?: boolean;
  onToggleFullscreen?: () => void;
  showFullscreenControl?: boolean;
  /** Live status strip between the scroll area and the footer, so it never covers question content. */
  status: React.ReactNode;
  footer: React.ReactNode;
  children: React.ReactNode;
}

export const PlacementExamShell: React.FC<Props> = ({
  deadlineMs,
  onExit,
  onTimeUp,
  focusKey,
  split = false,
  zoomPercent = 100,
  onZoomChange,
  showZoomControls = false,
  fullscreenError,
  isFullscreen = false,
  onToggleFullscreen,
  showFullscreenControl = false,
  status,
  footer,
  children,
}) => {
  const mainRef = useRef<HTMLElement>(null);

  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0 });
  }, [focusKey]);

  return (
    <PlacementOverlay className={`uc01-shell${showZoomControls ? ' has-zoom-controls' : ''}`}>
      <header className={`uc01-header${showZoomControls ? ' has-zoom-controls' : ''}`}>
        <button type="button" className="uc01-exit" onClick={onExit}>
          <X size={18} aria-hidden="true" />
          Thoát
        </button>
        <h1 className="uc01-header-title">
          <span className="uc01-header-mark" aria-hidden="true">
            <GraduationCap size={18} />
          </span>
          <span className="uc01-title-long">Kiểm tra đầu vào IELTS</span>
          <span className="uc01-title-short">Kiểm tra đầu vào</span>
        </h1>
        <div className="uc01-header-right">
          {showZoomControls && (
            <div className="uc01-zoom-controls" role="group" aria-label="Điều chỉnh cỡ chữ">
              <button
                type="button"
                className="uc01-zoom-button"
                onClick={() => onZoomChange?.(Math.max(80, zoomPercent - 10))}
                disabled={zoomPercent <= 80}
                aria-label="Thu nhỏ cỡ chữ"
                title="Thu nhỏ cỡ chữ"
              >
                <Minus size={16} aria-hidden="true" />
              </button>
              <span className="uc01-sr" role="status" aria-live="polite">
                Cỡ chữ {zoomPercent} phần trăm
              </span>
              <button
                type="button"
                className="uc01-zoom-button"
                onClick={() => onZoomChange?.(Math.min(140, zoomPercent + 10))}
                disabled={zoomPercent >= 140}
                aria-label="Phóng to cỡ chữ"
                title="Phóng to cỡ chữ"
              >
                <Plus size={16} aria-hidden="true" />
              </button>
            </div>
          )}
          {showFullscreenControl && (
            <button
              type="button"
              className="uc01-zoom-button uc01-fullscreen-button"
              onClick={onToggleFullscreen}
              aria-label={isFullscreen ? 'Thoát toàn màn hình' : 'Bật toàn màn hình'}
              title={isFullscreen ? 'Thoát toàn màn hình' : 'Bật toàn màn hình'}
            >
              {isFullscreen ? <Minimize size={16} aria-hidden="true" /> : <Maximize size={16} aria-hidden="true" />}
            </button>
          )}
          <PlacementTimer deadlineMs={deadlineMs} onTimeUp={onTimeUp} />
        </div>
      </header>
      {fullscreenError && (
        <p className="uc01-fullscreen-error" role="alert">
          {fullscreenError}
        </p>
      )}
      <main ref={mainRef} className={`uc01-stage${split ? ' is-split' : ''}`}>
        <div className="uc01-stack">
          <div className="uc01-card" style={{ ['--uc01-font-scale' as string]: zoomPercent / 100 }}>
            {children}
          </div>
        </div>
      </main>
      {status}
      {footer}
    </PlacementOverlay>
  );
};
