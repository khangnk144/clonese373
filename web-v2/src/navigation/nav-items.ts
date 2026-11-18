import { BarChart3, BrainCircuit, Clock3, Home, Mic, PenTool, Scale, Target } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';

export interface NavItem {
  id: UsecaseId;
  label: string;
  icon: LucideIcon;
  /** Short chip shown on home cards only (names-only navigation elsewhere). */
  badge?: string;
}

/** Pastel family of a group; class strings per tone live in tone-styles.ts. */
export type Tone = 'peach' | 'blush' | 'lavender';

export interface NavGroup {
  id: string;
  label: string;
  tone: Tone;
  items: readonly NavItem[];
}

const item = (id: UsecaseId, label: string, icon: LucideIcon, badge?: string): NavItem => ({ id, label, icon, badge });

const HOME = item('home', 'Trang chủ', Home);
const PLACEMENT = item('uc01-placement', 'Kiểm tra trình độ', Target, '4 kỹ năng');
const SPEAKING = item('uc03-speaking', 'Speaking', Mic, '3 phần');
const WRITING = item('uc02-writing', 'Writing', PenTool, 'Task 1 & 2');
const VOCAB = item('uc06-srs', 'Từ vựng', BrainCircuit, 'Flashcard');
const LONG_TEST = item('uc09-longtest', 'Thi thử 4 kỹ năng', Clock3, 'Tạm dừng được');
const PANEL = item('uc07-panel', 'Hội đồng chấm', Scale, '2 giám khảo');
const REPORTS = item('uc10-reports', 'Báo cáo & duyệt điểm', BarChart3, 'Giáo viên');

// Single source for top nav, sub-tabs, home cards, footer and breadcrumb. Order = learner journey.
export const NAV_GROUPS: readonly NavGroup[] = [
  { id: 'home', label: 'Trang chủ', tone: 'blush', items: [HOME] },
  { id: 'placement', label: 'Kiểm tra trình độ', tone: 'peach', items: [PLACEMENT] },
  { id: 'practice', label: 'Luyện tập', tone: 'blush', items: [SPEAKING, WRITING, VOCAB] },
  { id: 'exam', label: 'Thi thử', tone: 'peach', items: [LONG_TEST] },
  { id: 'review', label: 'Đánh giá', tone: 'lavender', items: [PANEL, REPORTS] },
];

const ALL_ITEMS: readonly NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

/** The learning features (everything except the home entry). */
export const FEATURE_COUNT = ALL_ITEMS.length - 1;

export const NAV_BY_ID: Readonly<Record<UsecaseId, NavItem>> = Object.fromEntries(
  ALL_ITEMS.map((i) => [i.id, i])
) as Record<UsecaseId, NavItem>;

export const groupById = (id: string): NavGroup => {
  const group = NAV_GROUPS.find((g) => g.id === id);
  if (!group) throw new Error(`Unknown nav group: ${id}`);
  return group;
};

export const groupOfItem = (itemId: UsecaseId): NavGroup =>
  NAV_GROUPS.find((g) => g.items.some((i) => i.id === itemId)) ?? NAV_GROUPS[0];

export const firstItemOf = (group: NavGroup): UsecaseId => group.items[0].id;
