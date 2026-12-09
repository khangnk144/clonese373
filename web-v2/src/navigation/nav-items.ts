import { Activity, BarChart3, BrainCircuit, Clock3, Home, Mic, PenTool, Target } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { Role } from '@legacy/services/auth-api';
import type { UsecaseId } from '@legacy/types/usecases';

export type NavRole = Role | 'guest';

export interface NavItem {
  id: UsecaseId;
  label: string;
  icon: LucideIcon;
  /** Short chip: home cards and the one-line description under the name in nav dropdowns. */
  badge?: string;
  /** Roles that see this entry. The same screen id may appear twice with a different label per role. */
  roles: readonly NavRole[];
}

/** Pastel family of a group; class strings per tone live in tone-styles.ts. */
export type Tone = 'peach' | 'blush' | 'lavender';

/** A top-nav entry: one item → plain link, several items → dropdown. */
export interface NavGroup {
  id: string;
  label: string;
  tone: Tone;
  items: readonly NavItem[];
}

const LEARNER: readonly NavRole[] = ['learner'];
const TEACHER: readonly NavRole[] = ['teacher'];
const BOTH: readonly NavRole[] = ['learner', 'teacher', 'guest'];
const LEARNER_OR_GUEST: readonly NavRole[] = ['learner', 'guest'];

const item = (
  id: UsecaseId,
  label: string,
  icon: LucideIcon,
  roles: readonly NavRole[],
  badge?: string
): NavItem => ({ id, label, icon, badge, roles });

const HOME = item('home', 'Trang chủ', Home, BOTH);
const PLACEMENT = item('uc01-placement', 'Kiểm tra đầu vào', Target, LEARNER_OR_GUEST, '4 kỹ năng');
const LONG_TEST = item('uc09-longtest', 'Thi thử 4 kỹ năng', Clock3, LEARNER_OR_GUEST, '175 phút');
const WRITING = item('uc02-writing', 'Writing', PenTool, LEARNER_OR_GUEST, 'Task 1 & 2 · Hội đồng chấm');
const SPEAKING = item('uc03-speaking', 'Speaking', Mic, LEARNER_OR_GUEST, '3 phần');
const VOCAB = item('uc06-srs', 'Từ vựng', BrainCircuit, LEARNER, 'Flashcard');
const MY_PROGRESS = item('uc10-reports', 'Tiến bộ của tôi', BarChart3, LEARNER, 'Điểm & mục tiêu tuần');
const REPORTS = item('uc10-reports', 'Báo cáo & duyệt điểm', BarChart3, TEACHER, 'Lớp được phân công');
const OPS = item('ops-dashboard', 'Vận hành', Activity, TEACHER, '5 chỉ số của agent');

// Single source for top nav (+ dropdowns), mobile menu, home cards, footer and breadcrumb. Order = learner journey.
// Learners practise; teachers review (accounts and roles come from the login, see docs/auth.md).
export const NAV_GROUPS: readonly NavGroup[] = [
  { id: 'home', label: 'Trang chủ', tone: 'blush', items: [HOME] },
  { id: 'placement', label: 'Kiểm tra đầu vào', tone: 'peach', items: [PLACEMENT] },
  { id: 'exam', label: 'Thi thử', tone: 'peach', items: [LONG_TEST] },
  { id: 'practice', label: 'Luyện đề', tone: 'blush', items: [WRITING, SPEAKING] },
  { id: 'review', label: 'Ôn tập', tone: 'blush', items: [VOCAB] },
  { id: 'progress', label: 'Tiến bộ của tôi', tone: 'lavender', items: [MY_PROGRESS] },
  { id: 'teacher', label: 'Báo cáo & duyệt điểm', tone: 'lavender', items: [REPORTS] },
  { id: 'ops', label: 'Vận hành', tone: 'lavender', items: [OPS] },
];

export interface SiteSection {
  title: string;
  tone: Tone;
  items: readonly NavItem[];
}

/** Navigation as one role sees it: only that role's groups and items, empty groups dropped. */
export interface RoleNav {
  groups: readonly NavGroup[];
  /** Home cards and footer columns: every group except home (the two single-test groups share one section). */
  sections: readonly SiteSection[];
  byId: (id: UsecaseId) => NavItem;
  groupOfItem: (id: UsecaseId) => NavGroup;
  canOpen: (id: UsecaseId) => boolean;
}

const cache = new Map<NavRole, RoleNav>();

export function buildNav(role: Role | null): RoleNav {
  const key: NavRole = role ?? 'guest';
  const hit = cache.get(key);
  if (hit) return hit;
  const groups: NavGroup[] = NAV_GROUPS.map((g) => ({
    ...g,
    items: g.items.filter((i) => i.roles.includes(key)),
  })).filter((g) => g.items.length > 0);
  const items = groups.flatMap((g) => g.items);
  const byIdMap = new Map(items.map((i) => [i.id, i]));
  const group = (id: string) => groups.find((g) => g.id === id);
  const section = (g: NavGroup): SiteSection => ({ title: g.label, tone: g.tone, items: g.items });
  const sections: SiteSection[] = [];
  const tests = [group('placement'), group('exam')].filter((g): g is NavGroup => g !== undefined);
  if (tests.length > 0) {
    sections.push({ title: 'Kiểm tra & thi thử', tone: tests[0].tone, items: tests.flatMap((g) => g.items) });
  }
  for (const g of groups) {
    if (g.id !== 'home' && g.id !== 'placement' && g.id !== 'exam') sections.push(section(g));
  }
  const nav: RoleNav = {
    groups,
    sections,
    byId: (id) => byIdMap.get(id) ?? HOME,
    groupOfItem: (id) => groups.find((g) => g.items.some((i) => i.id === id)) ?? groups[0],
    canOpen: (id) => byIdMap.has(id),
  };
  cache.set(key, nav);
  return nav;
}
