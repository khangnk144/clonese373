import { useRef } from 'react';
import type { PlacementSkill, PlacementState } from '../../types/placement';

const WEIGHTS: Record<PlacementSkill, number> = { reading: 30, listening: 30, writing: 20, speaking: 20 };

/** Phase-weighted progress (0-100) from server state only; 30 is a cap, not a required length. */
export function computeProgress(s: PlacementState): number {
  if (s.phase === 'finalizing' || s.phase === 'completed') return 100;
  let total = 0;
  for (const skill of Object.keys(WEIGHTS) as PlacementSkill[]) {
    const w = WEIGHTS[skill];
    const st = s.sections[skill];
    if (st === 'completed' || st === 'skipped') total += w;
    else if (st === 'in_progress') {
      if (skill === 'reading' || skill === 'listening') {
        const max = s.counts.skill_max || 1;
        total += w * Math.min(1, s.counts.skill_presented[skill] / max);
      } else if (skill === 'speaking' && s.step) {
        total += (w * (s.step.position - 1)) / Math.max(1, s.step.of);
      }
    }
  }
  return Math.round(Math.min(100, total));
}

/** Never decreases within an attempt. */
export function useMonotonicProgress(s: PlacementState | null): number {
  const ref = useRef<{ id: string; value: number }>({ id: '', value: 0 });
  if (!s) return 0;
  if (ref.current.id !== s.attempt_id) ref.current = { id: s.attempt_id, value: 0 };
  ref.current.value = Math.max(ref.current.value, computeProgress(s));
  return ref.current.value;
}
