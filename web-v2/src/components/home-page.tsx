import React from 'react';
import { PippiMascot } from '@legacy/components/PippiMascot';
import type { UsecaseId } from '@legacy/types/usecases';
import { useAuth } from '@legacy/components/auth/AuthGate';
import { useNav } from '../navigation/use-nav';
import { FeatureCard } from './feature-card';
import { TodayRow } from './today-row';

interface HomePageProps {
  onNavigate: (id: UsecaseId) => void;
}

const DESCRIPTIONS: Partial<Record<UsecaseId, string>> = {
  'uc01-placement': 'Ước lượng band 4 kỹ năng trong khoảng 30–40 phút.',
  'uc09-longtest': 'Đề đầy đủ 4 kỹ năng, 175 phút như thi trên máy.',
  'uc02-writing': 'Task 1 và Task 2, chấm theo 4 tiêu chí có dẫn chứng.',
  'uc07-panel': 'Hai giám khảo AI chấm độc lập, lệch nhiều thì có moderator.',
  'uc03-speaking': 'Part 1–3 với giám khảo Pippi, trả lời bằng văn bản.',
  'uc06-srs': 'Flashcard và bài ôn theo lịch lặp lại ngắt quãng.',
};

// Learner features in two even 2-column groups. Progress is reached from the band card; teachers get the
// review queue card (TodayRow) instead of a feature list.
const GROUPS: { title: string; ids: UsecaseId[] }[] = [
  { title: 'Thi & kiểm tra', ids: ['uc01-placement', 'uc09-longtest'] },
  { title: 'Luyện từng kỹ năng', ids: ['uc02-writing', 'uc07-panel', 'uc03-speaking', 'uc06-srs'] },
];

export const HomePage: React.FC<HomePageProps> = ({ onNavigate }) => {
  const nav = useNav();
  const { role } = useAuth();
  const teacher = role === 'teacher';
  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6">
      <section className="flex items-center gap-4">
        <PippiMascot mood="waving" size={76} />
        <div>
          <h1 className="font-display text-2xl font-extrabold leading-tight text-ink sm:text-3xl">
            {teacher ? (
              'Chào thầy cô!'
            ) : (
              <>
                Chào bạn, mình là <span className="text-blush-600">Pippi</span>!
              </>
            )}
          </h1>
          <p className="mt-1 text-ink-soft">
            {teacher
              ? 'Xem báo cáo tuần của lớp và duyệt các điểm Writing/Speaking do AI chấm.'
              : 'Hôm nay mình luyện gì nhé?'}
          </p>
        </div>
      </section>

      <TodayRow onNavigate={onNavigate} />

      {GROUPS.map(({ title, ids }) => {
        const items = ids.filter((id) => nav.canOpen(id)).map((id) => nav.byId(id));
        if (items.length === 0) return null;
        return (
          <section key={title} aria-label={title}>
            <h2 className="mb-3 text-sm font-semibold text-ink-soft">{title}</h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {items.map((item) => (
                <FeatureCard
                  key={item.id}
                  item={item}
                  description={DESCRIPTIONS[item.id] ?? item.badge ?? ''}
                  onOpen={() => onNavigate(item.id)}
                />
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
};
