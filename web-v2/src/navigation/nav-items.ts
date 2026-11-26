import { BarChart3, BrainCircuit, Clock3, Home, Mic, PenTool, Scale, Target } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';

export interface NavItem {
  id: UsecaseId;
  label: string;
  icon: LucideIcon;
  /** Short chip: home cards and the one-line description under the name in nav dropdowns. */
  badge?: string;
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

const item = (id: UsecaseId, label: string, icon: LucideIcon, badge?: string): NavItem => ({ id, label, icon, badge });

const HOME = item('home', 'Trang chủ', Home);
const PLACEMENT = item('uc01-placement', 'Kiểm tra đầu vào', Target, '4 kỹ năng');
const LONG_TEST = item('uc09-longtest', 'Thi thử 4 kỹ năng', Clock3, 'Tạm dừng được');
const WRITING = item('uc02-writing', 'Writing', PenTool, 'Task 1 & 2');
const SPEAKING = item('uc03-speaking', 'Speaking', Mic, '3 phần');
const VOCAB = item('uc06-srs', 'Từ vựng', BrainCircuit, 'Flashcard');
const PANEL = item('uc07-panel', 'Hội đồng chấm', Scale, '2 giám khảo');
const REPORTS = item('uc10-reports', 'Báo cáo & duyệt điểm', BarChart3, 'Tiến độ học tập');

// Single source for top nav (+ dropdowns), mobile menu, home cards, footer and breadcrumb. Order = learner journey.
// "Giáo viên" is a temporary public entry until accounts/roles exist.
export const NAV_GROUPS: readonly NavGroup[] = [
  { id: 'home', label: 'Trang chủ', tone: 'blush', items: [HOME] },
  { id: 'placement', label: 'Kiểm tra đầu vào', tone: 'peach', items: [PLACEMENT] },
  { id: 'exam', label: 'Thi thử', tone: 'peach', items: [LONG_TEST] },
  { id: 'practice', label: 'Luyện đề', tone: 'blush', items: [WRITING, SPEAKING] },
  { id: 'review', label: 'Ôn tập', tone: 'blush', items: [VOCAB] },
  { id: 'teacher', label: 'Giáo viên', tone: 'lavender', items: [PANEL, REPORTS] },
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

export interface SiteSection {
  title: string;
  tone: Tone;
  items: readonly NavItem[];
}

const sectionOf = (groupId: string): SiteSection => {
  const { label, tone, items } = groupById(groupId);
  return { title: label, tone, items };
};

// Home card sections and footer columns: every nav group except home; the two single-test groups share one section.
export const SITE_SECTIONS: readonly SiteSection[] = [
  {
    title: 'Kiểm tra & thi thử',
    tone: groupById('placement').tone,
    items: [...groupById('placement').items, ...groupById('exam').items],
  },
  sectionOf('practice'),
  sectionOf('review'),
  sectionOf('teacher'),
];
