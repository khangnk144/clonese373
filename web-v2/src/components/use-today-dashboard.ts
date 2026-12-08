import { useEffect, useState } from 'react';
import { authApi } from '@legacy/services/auth-api';
import type { MyRecord, Role } from '@legacy/services/auth-api';
import { api } from '@legacy/services/api-client';
import { reportsApi } from '@legacy/services/reports-api';

export type SkillBand = { skill: MyRecord['skill']; band: number };

export interface TodayData {
  /** Mock exam numbers (1..3) with a saved, unfinished attempt in this browser. */
  mockInProgress: number[];
  /** null while loading or when the request failed: the tile is hidden. */
  dueCards: number | null;
  latestBands: SkillBand[];
  pendingReviews: number | null;
}

const SKILL_ORDER: MyRecord['skill'][] = ['reading', 'listening', 'writing', 'speaking'];

/** Latest visible band per skill; records come oldest first and pending/rejected ones carry no band. */
function latestBandPerSkill(records: MyRecord[]): SkillBand[] {
  const latest = new Map<MyRecord['skill'], number>();
  for (const r of records) if (r.visible_band !== null) latest.set(r.skill, r.visible_band);
  return SKILL_ORDER.flatMap((skill) => (latest.has(skill) ? [{ skill, band: latest.get(skill) as number }] : []));
}

export function useTodayDashboard(role: Role | null, userId: string): TodayData {
  const [data, setData] = useState<TodayData>({
    mockInProgress: [],
    dueCards: null,
    latestBands: [],
    pendingReviews: null,
  });

  useEffect(() => {
    if (!role || !userId) return;
    let alive = true;
    const patch = (p: Partial<TodayData>) => alive && setData((d) => ({ ...d, ...p }));
    if (role === 'teacher') {
      reportsApi.teacherReviews().then((r) => patch({ pendingReviews: r.count })).catch(() => undefined);
    } else {
      patch({ mockInProgress: [1, 2, 3].filter((n) => localStorage.getItem(`mock-exam-bank-v2-${userId}-${n}`)) });
      api.srsStats().then((s) => patch({ dueCards: s.due })).catch(() => undefined);
      authApi.myRecords().then((r) => patch({ latestBands: latestBandPerSkill(r.records) })).catch(() => undefined);
    }
    return () => {
      alive = false;
    };
  }, [role, userId]);

  return data;
}
