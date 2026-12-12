import React, { useState } from 'react';
import { ArrowRight, BookOpen, Check, Clock, Headphones, Info, Loader2, Mic, PenLine, Play } from 'lucide-react';
import type { UiError } from './usePlacementSession';
import { ConfirmDialog } from './ConfirmDialog';

interface Props {
  starting: boolean;
  cancelling: boolean;
  error: UiError | null;
  fullscreenError?: string | null;
  hasActiveAttempt: boolean;
  onStart: () => void;
  onResume: () => void;
  onStartNew: () => void;
}

const BENEFITS = [
  'Đánh giá Listening, Reading, Writing và Speaking',
  'Độ khó Reading/Listening tự điều chỉnh theo kết quả từng cụm',
  'Nhận khoảng band và độ tin cậy cho từng kỹ năng',
  'Gợi ý 1–3 kỹ năng cần ưu tiên',
];

const SKILLS = [
  { icon: BookOpen, name: 'Reading', text: 'Câu hỏi theo từng cụm 5 câu, độ khó đổi theo kết quả. Reading và Listening tổng cộng tối đa 30 câu.' },
  { icon: Headphones, name: 'Listening', text: 'Nghe audio và trả lời theo cụm, độ khó thay đổi theo kết quả. Cần tai nghe hoặc loa.' },
  { icon: PenLine, name: 'Writing', text: 'Một bài viết dạng Task 2, ít nhất 250 từ.' },
  { icon: Mic, name: 'Speaking', text: 'Part 1, 4–6 câu hỏi. Bạn gõ câu trả lời hoặc ghi âm, không bắt buộc dùng micro.' },
];

export const PlacementIntro: React.FC<Props> = ({
  starting,
  cancelling,
  error,
  fullscreenError,
  hasActiveAttempt,
  onStart,
  onResume,
  onStartNew,
}) => {
  const [confirmNew, setConfirmNew] = useState(false);
  const busy = starting || cancelling;

  return (
    <div className="uc01-page">
      <section className="uc01-hero">
        <div className="uc01-hero-copy">
          <p className="uc01-eyebrow">IELTS Academic · Kiểm tra đầu vào thích ứng</p>
          <h1 className="uc01-h1">Ước lượng trình độ IELTS hiện tại của bạn</h1>
          <p className="uc01-lead">
            Bài kiểm tra đầu vào 4 kỹ năng trong khoảng 30–40 phút. Hệ thống điều chỉnh độ khó dựa trên câu trả lời và trả về band
            ước lượng cùng kỹ năng cần ưu tiên.
          </p>
          <ul className="uc01-checks">
            {BENEFITS.map((b) => (
              <li key={b}>
                <span className="uc01-check-icon" aria-hidden="true">
                  <Check size={14} strokeWidth={3} />
                </span>
                {b}
              </li>
            ))}
          </ul>

          {hasActiveAttempt ? (
            <div className="uc01-cta-row">
              <button type="button" className="uc01-btn uc01-btn-primary uc01-btn-lg" onClick={onResume} disabled={busy}>
                <Play size={18} aria-hidden="true" /> Tiếp tục bài đang làm
              </button>
              <button type="button" className="uc01-btn uc01-btn-ghost uc01-btn-lg" onClick={() => setConfirmNew(true)} disabled={busy}>
                Bắt đầu bài mới
              </button>
            </div>
          ) : (
            <div className="uc01-cta-row">
              <button type="button" className="uc01-btn uc01-btn-primary uc01-btn-lg" onClick={onStart} disabled={busy}>
                {starting ? (
                  <>
                    <Loader2 size={18} className="uc01-spin animate-spin" aria-hidden="true" /> Đang chuẩn bị bài kiểm tra…
                  </>
                ) : (
                  <>
                    Bắt đầu kiểm tra <ArrowRight size={18} aria-hidden="true" />
                  </>
                )}
              </button>
              <span className="uc01-cta-meta">
                <Clock size={16} aria-hidden="true" /> Khoảng 30–40 phút
              </span>
            </div>
          )}
          <div role="status" aria-live="polite">
            {fullscreenError && (
              <p className="uc01-inline-error" role="alert">
                {fullscreenError}
              </p>
            )}
            {error && (
              <p className="uc01-inline-error" role="alert">
                <span>{error.message}</span>
                {error.retry && (
                  <button type="button" className="uc01-btn uc01-btn-ghost" onClick={error.retry} disabled={busy}>
                    Thử lại
                  </button>
                )}
              </p>
            )}
          </div>
        </div>
        <div className="uc01-hero-art" aria-hidden="true">
          <span className="uc01-spark uc01-spark-1" />
          <span className="uc01-spark uc01-spark-2" />
          <div className="uc01-art-grid">
            {SKILLS.map(({ icon: Icon, name }) => (
              <span key={name} className="uc01-art-tile">
                <Icon size={36} />
                {name}
              </span>
            ))}
          </div>
          <span className="uc01-art-chip">
            <Clock size={16} /> 30–40 phút · 4 kỹ năng
          </span>
        </div>
      </section>

      <section className="uc01-skill-grid" aria-label="Các phần của bài kiểm tra">
        {SKILLS.map(({ icon: Icon, name, text }) => (
          <article key={name} className="uc01-skill-tile">
            <span className="uc01-tile-icon" aria-hidden="true">
              <Icon size={22} />
            </span>
            <h2>{name}</h2>
            <p>{text}</p>
          </article>
        ))}
      </section>

      <aside className="uc01-note-box" aria-labelledby="uc01-note-title">
        <Info size={20} aria-hidden="true" />
        <div>
          <h2 id="uc01-note-title">Trước khi bắt đầu</h2>
          <ul>
            <li>Cần tai nghe hoặc loa; bạn có thể nghe lại và tua audio.</li>
            <li>Speaking: gõ câu trả lời hoặc ghi âm (micro không bắt buộc).</li>
            <li>
              Bài chỉ là ước lượng phục vụ luyện tập, không phải bài thi chính thức; đồng hồ 35 phút chỉ để tham khảo, bài không tự nộp
              khi hết giờ.
            </li>
          </ul>
        </div>
      </aside>

      {confirmNew && (
        <ConfirmDialog
          title="Bắt đầu bài mới?"
          onClose={() => setConfirmNew(false)}
          actions={[
            { label: 'Giữ bài đang làm', onClick: () => setConfirmNew(false), variant: 'primary' },
            { label: 'Hủy bài cũ và bắt đầu mới', onClick: () => (setConfirmNew(false), onStartNew()), variant: 'danger' },
          ]}
        >
          <p>Bài đang làm sẽ bị hủy và không thể tiếp tục. Phần đã nộp trong bài đó sẽ không được dùng cho bài mới.</p>
        </ConfirmDialog>
      )}
    </div>
  );
};
