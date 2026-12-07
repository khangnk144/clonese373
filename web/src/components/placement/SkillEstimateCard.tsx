import React from 'react';
import { BookOpen, Headphones, Mic, PenLine } from 'lucide-react';
import type { PlacementSkill, PlacementSkillEstimate } from '../../types/placement';
import { CONFIDENCE_LABEL, fmtBand, skillLabel } from './placementLabels';

const ICON = { reading: BookOpen, listening: Headphones, writing: PenLine, speaking: Mic } as const;
const SCALE_MAX = 9;

/** Renders one server-provided estimate as-is. A null band is "—", never a made-up number. */
export const SkillEstimateCard: React.FC<{ estimate: PlacementSkillEstimate }> = ({ estimate }) => {
  const Icon = ICON[estimate.skill as PlacementSkill] ?? BookOpen;
  const hasBand = estimate.band_estimate !== null;
  const pending = estimate.band_source === 'pending_review';
  const [lo, hi] = estimate.band_range;
  const hasRange = hasBand && typeof lo === 'number' && typeof hi === 'number';
  return (
    <article className={`uc01-est${hasBand ? '' : ' is-empty'}`}>
      <header className="uc01-est-head">
        <Icon size={20} aria-hidden="true" />
        <h3>{skillLabel(estimate.skill)}</h3>
        <span className={`uc01-chip uc01-chip-${estimate.confidence}`}>Độ tin cậy: {CONFIDENCE_LABEL[estimate.confidence] ?? estimate.confidence}</span>
      </header>
      <p className="uc01-est-band" aria-label={pending ? 'Đang chờ giáo viên duyệt' : hasBand ? `Band ước lượng ${fmtBand(estimate.band_estimate)}` : 'Chưa đủ dữ liệu ước lượng'}>
        {fmtBand(estimate.band_estimate)}
      </p>
      <p className="uc01-est-cap">Điểm ước lượng</p>
      {pending ? (
        <p className="uc01-est-range">{estimate.band_label ?? 'Đang chờ giáo viên duyệt'}</p>
      ) : hasRange ? (
        <>
          <p className="uc01-est-range">
            Khoảng {fmtBand(lo)}–{fmtBand(hi)}
          </p>
          <div className="uc01-scale" aria-hidden="true">
            <span style={{ left: `${(lo / SCALE_MAX) * 100}%`, width: `${((hi - lo) / SCALE_MAX) * 100}%` }} />
          </div>
        </>
      ) : (
        <p className="uc01-est-range">
          Chưa đủ dữ liệu — khoảng rộng {fmtBand(lo ?? 0)}–{fmtBand(hi ?? 9)}
        </p>
      )}
      <p className="uc01-est-evidence">{estimate.evidence}</p>
    </article>
  );
};
