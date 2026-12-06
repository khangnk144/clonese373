import React from 'react';
import { Check, CircleDot, Loader2, Minus, X } from 'lucide-react';
import type { PlacementEnvelopeStep } from '../../types/placement';
import type { UiError } from './usePlacementSession';
import { DEFAULT_STEPS, STEP_LABEL } from './placementLabels';
import { PlacementOverlay } from './PlacementOverlay';

interface Props {
  /** Real step statuses from the server; null while the request is still in flight. */
  steps: PlacementEnvelopeStep[] | null;
  running: boolean;
  error: UiError | null;
  onRetry: () => void;
  onLeave: () => void;
}

const STATUS_TEXT = { pending: 'Chờ xử lý', done: 'Hoàn tất', skipped: 'Bỏ qua (không có dữ liệu)', failed: 'Thất bại' } as const;

export const PlacementFinalizing: React.FC<Props> = ({ steps, running, error, onRetry, onLeave }) => {
  const rows = steps && steps.length > 0 ? steps : DEFAULT_STEPS;
  return (
    <PlacementOverlay className="uc01-center-screen">
      <section className="uc01-final-card" aria-live="polite">
        <h1 className="uc01-final-title">Đang tổng hợp kết quả của bạn</h1>
        <ul className="uc01-steps">
          {rows.map((s) => {
            const live = running && !steps;
            return (
              <li key={s.step} className={`uc01-step is-${live ? 'running' : s.status}`}>
                <span className="uc01-step-icon" aria-hidden="true">
                  {live ? (
                    <Loader2 size={18} className="uc01-spin animate-spin" />
                  ) : s.status === 'done' ? (
                    <Check size={18} />
                  ) : s.status === 'failed' ? (
                    <X size={18} />
                  ) : s.status === 'skipped' ? (
                    <Minus size={18} />
                  ) : (
                    <CircleDot size={18} />
                  )}
                </span>
                <span className="uc01-step-name">{STEP_LABEL[s.step] ?? s.step}</span>
                <span className="uc01-step-state">{live ? 'Đang xử lý' : STATUS_TEXT[s.status]}</span>
              </li>
            );
          })}
        </ul>
        {error && !running && (
          <div className="uc01-inline-error" role="alert">
            <span>{error.message}</span>
            <button type="button" className="uc01-btn uc01-btn-primary" onClick={onRetry}>
              Thử tổng hợp lại
            </button>
            <button type="button" className="uc01-btn uc01-btn-ghost" onClick={onLeave}>
              Thoát
            </button>
          </div>
        )}
      </section>
    </PlacementOverlay>
  );
};
