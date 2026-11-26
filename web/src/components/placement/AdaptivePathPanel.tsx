import React from 'react';
import { ArrowRight } from 'lucide-react';
import type { PlacementClusterRecord, PlacementSkill } from '../../types/placement';
import { DECISION_LABEL, STOP_REASON_LABEL, levelLabel, skillLabel } from './placementLabels';

interface Props {
  path: string[];
  trace: PlacementClusterRecord[];
}

const SKILLS: PlacementSkill[] = ['reading', 'listening'];

/** Shows the backend's recorded branching only; nothing is inferred from final scores. */
export const AdaptivePathPanel: React.FC<Props> = ({ path, trace }) => (
  <section className="uc01-panel" aria-labelledby="uc01-path-title">
    <h2 id="uc01-path-title" className="uc01-h3">
      Lộ trình độ khó của bài kiểm tra
    </h2>
    {path.length > 0 ? (
      <ol className="uc01-path" aria-label="Thứ tự mức độ khó theo từng cụm">
        {path.map((lvl, i) => (
          <li key={i} className="uc01-path-chip">
            <span>{levelLabel(lvl)}</span>
            {i < path.length - 1 && <ArrowRight size={14} aria-hidden="true" />}
          </li>
        ))}
      </ol>
    ) : (
      <p className="uc01-hint">Chưa có cụm Reading/Listening nào được chấm.</p>
    )}
    {SKILLS.map((skill) => {
      const rows = trace.filter((c) => c.skill === skill);
      if (rows.length === 0) return null;
      return (
        <div key={skill} className="uc01-path-skill">
          <h3 className="uc01-h4">{skillLabel(skill)}</h3>
          <ul className="uc01-cluster-list">
            {rows.map((c) => (
              <li key={c.cluster_id}>
                <strong>Cụm {c.cluster_index}</strong> · {levelLabel(c.prior_difficulty)}:{' '}
                {c.considered > 0 ? `${c.correct}/${c.considered} câu đúng` : 'chưa trả lời câu nào'}
                {c.skipped > 0 ? `, bỏ qua ${c.skipped}` : ''} → {DECISION_LABEL[c.decision] ?? c.decision}
                {c.decision === 'stop' && c.stop_reason ? ` (${STOP_REASON_LABEL[c.stop_reason] ?? c.stop_reason})` : ''}
              </li>
            ))}
          </ul>
        </div>
      );
    })}
  </section>
);
