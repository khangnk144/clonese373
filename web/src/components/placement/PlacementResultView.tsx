import React, { useState } from 'react';
import { RotateCcw } from 'lucide-react';
import type { PlacementResultEnvelope, PlacementSkill } from '../../types/placement';
import { FOCUS_ADVICE, fmtBand, skillLabel } from './placementLabels';
import { ConfirmDialog } from './ConfirmDialog';
import { SkillEstimateCard } from './SkillEstimateCard';
import { AdaptivePathPanel } from './AdaptivePathPanel';
import { ResultJsonPanel } from './ResultJsonPanel';
import { PlacementDeleteResult } from './PlacementDeleteResult';
import { DraftBadge } from './DraftBadge';

interface Props {
  envelope: PlacementResultEnvelope;
  onNewAttempt: () => void;
  /** After the attempt was deleted on the server: clear local state and return to the intro. */
  onDeleted: () => void;
}

export const PlacementResultView: React.FC<Props> = ({ envelope, onNewAttempt, onDeleted }) => {
  const [confirmNew, setConfirmNew] = useState(false);
  const result = envelope.result;
  if (!result) return null;

  const missing = result.skills.filter((s) => s.band_estimate === null).map((s) => skillLabel(s.skill));
  const pendingReview = result.skills.filter((s) => s.band_source === 'pending_review').map((s) => skillLabel(s.skill));
  // Neutral wording instead of weakness advice when the server says the bands cannot be compared.
  const noEvidence = result.focus_basis === 'insufficient_evidence' || result.skills.every((s) => s.band_estimate === null);
  const when = envelope.finalized_at ? new Date(envelope.finalized_at * 1000).toLocaleString('vi-VN') : null;

  return (
    <div className="uc01-page uc01-result">
      <header className="uc01-result-top">
        <div>
          <p className="uc01-eyebrow">Kết quả kiểm tra đầu vào</p>
          <DraftBadge show={envelope.draft_items} />
          <p className="uc01-hint">
            {when}
            {when ? ' · ' : ''}Mã kết quả <code>{envelope.run_id}</code>
          </p>
        </div>
        <div className="uc01-result-actions">
          <button type="button" className="uc01-btn uc01-btn-ghost" onClick={() => setConfirmNew(true)}>
            <RotateCcw size={16} aria-hidden="true" /> Làm bài mới
          </button>
          <PlacementDeleteResult attemptId={envelope.attempt_id} onDeleted={onDeleted} />
        </div>
      </header>

      {envelope.status === 'incomplete' && (
        <p className="uc01-banner" role="status">
          Kết quả chưa đầy đủ: {missing.length > 0 ? `${missing.join(', ')} chưa đủ dữ liệu ước lượng.` : 'một số kỹ năng chưa đủ dữ liệu.'}
        </p>
      )}

      <section className="uc01-overall" aria-labelledby="uc01-overall-title">
        <div>
          <h1 id="uc01-overall-title" className="uc01-h3">
            Overall band ước lượng
          </h1>
          <p className="uc01-overall-band">{fmtBand(result.overall_estimate)}</p>
          {result.overall_estimate === null && (
            <p className="uc01-hint">
              Chưa đủ dữ liệu{missing.length > 0 ? `: thiếu ${missing.join(', ')}` : ''}. Hoàn tất đủ 4 kỹ năng để có overall.
            </p>
          )}
          {pendingReview.length > 0 && (
            <p className="uc01-hint">Đang chờ giáo viên duyệt: {pendingReview.join(', ')}. Overall hiện sau khi được duyệt.</p>
          )}
          <p className="uc01-disclaimer">{result.disclaimer}</p>
        </div>
        <dl className="uc01-overall-meta">
          <div>
            <dt>Số câu đã trả lời</dt>
            <dd>{result.items_answered}</dd>
          </div>
          <div>
            <dt>Nên ưu tiên luyện</dt>
            <dd>{!noEvidence && result.recommended_focus.length > 0 ? result.recommended_focus.map(skillLabel).join(', ') : '—'}</dd>
          </div>
        </dl>
      </section>

      <section aria-label="Kết quả theo kỹ năng">
        <div className="uc01-est-grid">
          {result.skills.map((s) => (
            <SkillEstimateCard key={s.skill} estimate={s} />
          ))}
        </div>
        <p className="uc01-disclaimer">{result.disclaimer}</p>
      </section>

      <section className="uc01-panel" aria-labelledby="uc01-evidence-title">
        <h2 id="uc01-evidence-title" className="uc01-h3">
          Bằng chứng theo kỹ năng
        </h2>
        {result.skills.map((s) => (
          <details key={s.skill} className="uc01-details">
            <summary>{skillLabel(s.skill)}</summary>
            <p>{s.evidence}</p>
          </details>
        ))}
      </section>

      <AdaptivePathPanel path={result.path} trace={envelope.adaptive_trace ?? []} />

      <section className="uc01-panel" aria-labelledby="uc01-focus-title">
        <h2 id="uc01-focus-title" className="uc01-h3">
          Nên ưu tiên luyện
        </h2>
        {noEvidence ? (
          <p className="uc01-hint">Hoàn tất các kỹ năng còn thiếu để nhận gợi ý ưu tiên.</p>
        ) : result.recommended_focus.length > 0 ? (
          <ul className="uc01-focus">
            {result.recommended_focus.map((f) => (
              <li key={f}>
                <strong>{skillLabel(f)}</strong>: {FOCUS_ADVICE[f as PlacementSkill] ?? 'Dành thêm thời gian luyện kỹ năng này.'}
              </li>
            ))}
          </ul>
        ) : (
          <p className="uc01-hint">Chưa đủ dữ liệu để gợi ý kỹ năng ưu tiên.</p>
        )}
      </section>

      <ResultJsonPanel envelope={envelope} />

      {confirmNew && (
        <ConfirmDialog
          title="Làm bài kiểm tra mới?"
          onClose={() => setConfirmNew(false)}
          actions={[
            { label: 'Ở lại kết quả', onClick: () => setConfirmNew(false), variant: 'primary' },
            { label: 'Làm bài mới', onClick: () => (setConfirmNew(false), onNewAttempt()) },
          ]}
        >
          <p>Bạn sẽ quay lại trang giới thiệu để bắt đầu một bài mới. Kết quả này vẫn nằm trên máy chủ nhưng không còn hiển thị ở đây.</p>
        </ConfirmDialog>
      )}
    </div>
  );
};
