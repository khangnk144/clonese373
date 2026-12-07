import React from 'react';
import { ArrowRight } from 'lucide-react';

interface Props {
  progress: number;
  answered: number;
  busy: boolean;
  ctaLabel: string;
  ctaDisabled: boolean;
  onCta: () => void;
  skipLabel?: string;
  onSkip?: () => void;
}

export const PlacementFooter: React.FC<Props> = ({
  progress,
  answered,
  busy,
  ctaLabel,
  ctaDisabled,
  onCta,
  skipLabel = 'Bỏ qua',
  onSkip,
}) => (
  <footer className="uc01-footer">
    <div
      className="uc01-rail"
      role="progressbar"
      aria-label="Tiến độ bài kiểm tra"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={progress}
    >
      <div className="uc01-rail-fill" style={{ width: `${progress}%` }} />
    </div>
    <div className="uc01-footer-row">
      <span className="uc01-footer-note">Đã trả lời {answered} câu</span>
      <div className="uc01-footer-actions">
        {onSkip && (
          <button type="button" className="uc01-btn uc01-btn-text" onClick={onSkip} disabled={busy}>
            {skipLabel}
          </button>
        )}
        <button type="button" className="uc01-btn uc01-btn-primary" onClick={onCta} disabled={busy || ctaDisabled}>
          {ctaLabel}
          <ArrowRight size={18} aria-hidden="true" />
        </button>
      </div>
    </div>
  </footer>
);
