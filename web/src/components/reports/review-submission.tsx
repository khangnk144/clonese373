import React, { useState } from 'react';
import { FileText, Loader2 } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { reportsApi } from '../../services/reports-api';
import type { SubmissionPart, TeacherSubmission } from '../../services/reports-api';

type Load = { state: 'idle' } | { state: 'loading' } | { state: 'error'; message: string } | { state: 'done'; data: TeacherSubmission };

const EmptyAnswer = () => <span className="text-[#75606F]">Bỏ trống</span>;

const EssayPart: React.FC<{ part: SubmissionPart }> = ({ part }) => (
  <div className="space-y-2">
    {part.prompt && (
      <p className="whitespace-pre-wrap rounded-xl border border-[#F3E3E3] bg-[#FFF5F8] p-3 text-sm text-[#75606F]">{part.prompt}</p>
    )}
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-[#45303F]">{part.text ?? <EmptyAnswer />}</p>
    {part.text && <p className="text-xs tabular-nums text-[#75606F]">{part.word_count ?? 0} từ</p>}
  </div>
);

const TurnsPart: React.FC<{ part: SubmissionPart }> = ({ part }) => (
  <ol className="space-y-3">
    {(part.turns ?? []).map((turn, i) => (
      <li key={i} className="space-y-1 text-sm">
        <p className="whitespace-pre-wrap text-[#75606F]">{turn.question}</p>
        <p className="whitespace-pre-wrap text-[#45303F]">{turn.answer}</p>
      </li>
    ))}
  </ol>
);

/** Shows the learner's own submission behind a score, fetched once on first open (read-only). */
export const ReviewSubmission: React.FC<{ recordId: string }> = ({ recordId }) => {
  const [open, setOpen] = useState(false);
  const [load, setLoad] = useState<Load>({ state: 'idle' });

  const fetchOnce = async () => {
    setLoad({ state: 'loading' });
    try {
      setLoad({ state: 'done', data: await reportsApi.teacherSubmission(recordId) });
    } catch (err) {
      setLoad({ state: 'error', message: err instanceof ApiError ? err.detail : 'Không tải được bài làm.' });
    }
  };

  const toggle = () => {
    const next = !open;
    setOpen(next);
    if (next && (load.state === 'idle' || load.state === 'error')) void fetchOnce();
  };

  return (
    <div className="space-y-3">
      <button type="button" onClick={toggle} aria-expanded={open}
        className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-[#F3E3E3] bg-white px-3 py-1.5 text-sm font-semibold text-[#45303F] hover:bg-[#FFF5F8]">
        <FileText className="h-4 w-4" aria-hidden="true" />
        {open ? 'Ẩn bài làm' : 'Xem bài làm'}
      </button>
      {open && (
        <div className="space-y-4 rounded-xl border border-[#F3E3E3] bg-white p-4">
          {load.state === 'loading' && (
            <p role="status" className="inline-flex items-center gap-2 text-sm text-[#75606F]">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Đang tải bài làm...
            </p>
          )}
          {load.state === 'error' && (
            <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{load.message}</p>
          )}
          {load.state === 'done' && !load.data.available && (
            <p className="text-sm text-[#75606F]">{load.data.note}</p>
          )}
          {load.state === 'done' && load.data.available && load.data.parts.map((part, i) => (
            <section key={i} className="space-y-2">
              <h4 className="text-sm font-semibold text-[#45303F]">{part.title}</h4>
              {part.kind === 'essay' ? <EssayPart part={part} /> : <TurnsPart part={part} />}
            </section>
          ))}
        </div>
      )}
    </div>
  );
};
