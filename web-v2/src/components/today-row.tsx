import React from 'react';
import { BookOpenCheck, ChevronRight, ClipboardCheck, Clock3 } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';
import { useAuth } from '@legacy/components/auth/AuthGate';
import { useTodayDashboard } from './use-today-dashboard';

interface TodayRowProps {
  onNavigate: (id: UsecaseId) => void;
}

const SKILLS = [
  ['reading', 'Reading'],
  ['listening', 'Listening'],
  ['writing', 'Writing'],
  ['speaking', 'Speaking'],
] as const;

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-2';

const Reminder: React.FC<{ icon: React.ElementType; onClick: () => void; children: React.ReactNode }> = ({
  icon: Icon,
  onClick,
  children,
}) => (
  <button
    type="button"
    onClick={onClick}
    className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm text-ink transition-colors hover:bg-blush-50 ${FOCUS}`}
  >
    <Icon className="h-4 w-4 shrink-0 text-blush-600" aria-hidden="true" />
    <span className="min-w-0 flex-1">{children}</span>
    <ChevronRight className="h-4 w-4 shrink-0 text-ink-soft" aria-hidden="true" />
  </button>
);

// Learner: latest visible band per skill + things waiting today. Teacher: the review queue.
// Data that is loading or failed is simply not shown.
export const TodayRow: React.FC<TodayRowProps> = ({ onNavigate }) => {
  const { role, user } = useAuth();
  const { mockInProgress, dueCards, latestBands, pendingReviews } = useTodayDashboard(role, user?.user_id ?? '');

  if (!role || !user) return null;

  if (role === 'teacher') {
    // Always rendered: it is the teacher's way into the class view even if the count failed to load.
    return (
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-line bg-surface p-5">
        <div className="flex items-center gap-3">
          <ClipboardCheck className="h-5 w-5 text-blush-600" aria-hidden="true" />
          {pendingReviews === null ? (
            <p className="text-ink">Báo cáo tuần và điểm chờ duyệt của lớp</p>
          ) : (
            <p className="text-ink">
              <span className="text-2xl font-bold tabular-nums">{pendingReviews}</span>{' '}
              <span className="text-ink-soft">bài đang chờ thầy cô duyệt điểm</span>
            </p>
          )}
        </div>
        <button
          type="button"
          onClick={() => onNavigate('uc10-reports')}
          className={`rounded-xl bg-blush-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blush-700 ${FOCUS}`}
        >
          {pendingReviews ? 'Duyệt ngay' : 'Xem báo cáo lớp'}
        </button>
      </section>
    );
  }

  const band = (skill: string) => latestBands.find((b) => b.skill === skill)?.band;
  const reminders = [
    ...mockInProgress.map((n) => (
      <Reminder key={`mock-${n}`} icon={Clock3} onClick={() => onNavigate('uc09-longtest')}>
        Bài thi thử {n} đang làm dở
      </Reminder>
    )),
    ...(dueCards ? [
      <Reminder key="due" icon={BookOpenCheck} onClick={() => onNavigate('uc06-srs')}>
        {dueCards} thẻ từ vựng đến hạn ôn
      </Reminder>,
    ] : []),
  ];

  return (
    <section className="rounded-2xl border border-line bg-surface">
      <div className="flex items-center justify-between px-5 pt-4">
        <h2 className="text-sm font-semibold text-ink">Band gần nhất</h2>
        <button
          type="button"
          onClick={() => onNavigate('uc10-reports')}
          className={`rounded-lg text-sm font-semibold text-blush-600 hover:text-blush-700 ${FOCUS}`}
        >
          Xem tiến bộ →
        </button>
      </div>
      <dl className="grid grid-cols-2 gap-px px-5 pb-4 pt-3 sm:grid-cols-4">
        {SKILLS.map(([skill, label]) => {
          const value = band(skill);
          return (
            <div key={skill} className="py-1">
              <dt className="text-xs text-ink-soft">{label}</dt>
              <dd className="mt-0.5 text-2xl font-bold tabular-nums text-ink">
                {value === undefined ? <span className="text-ink-soft/60">–</span> : value.toFixed(1)}
              </dd>
            </div>
          );
        })}
      </dl>
      {reminders.length > 0 && <div className="border-t border-line p-2">{reminders}</div>}
      <p className="border-t border-line px-5 py-2.5 text-xs text-ink-soft">
        Điểm ước lượng do AI chấm (hoặc giáo viên đã duyệt), chỉ dùng để luyện tập.
      </p>
    </section>
  );
};
