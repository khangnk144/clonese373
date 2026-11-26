import React, { useEffect, useRef } from 'react';
import { CheckCircle2, Headphones } from 'lucide-react';
import type { PlacementTransition } from '../../types/placement';
import { skillLabel } from './placementLabels';

export const SkillTransition: React.FC<{ transition: PlacementTransition }> = ({ transition }) => {
  const heading = useRef<HTMLHeadingElement>(null);
  const next = transition.next_phase;
  const nextIsSkill = next === 'listening' || next === 'writing' || next === 'speaking' || next === 'reading';

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, []);

  return (
    <div className="uc01-question uc01-center">
      <span className="uc01-ok" aria-hidden="true">
        <CheckCircle2 size={40} />
      </span>
      <h2 ref={heading} tabIndex={-1} className="uc01-instruction">
        Hoàn thành phần {skillLabel(transition.completed_skill)}
      </h2>
      {nextIsSkill && <p className="uc01-next">Tiếp theo: {skillLabel(next)}</p>}
      {next === 'listening' && (
        <p className="uc01-hint uc01-note">
          <Headphones size={16} aria-hidden="true" /> Hãy chuẩn bị tai nghe hoặc loa. Bạn có thể nghe lại và tua audio.
        </p>
      )}
      <p className="uc01-hint">Kết quả chỉ hiện ở cuối bài kiểm tra.</p>
    </div>
  );
};
