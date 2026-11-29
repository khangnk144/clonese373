import React, { useState } from 'react';
import { Loader2, Send } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import type { AssistantAnswer } from '../../types/reports';
import { ErrorNote } from './BandChip';

interface Props {
  ask: (question: string) => Promise<AssistantAnswer>;
  hint: string;
}

/** Q&A box over the report tools. The server decides what the caller may ask about. */
export const AssistantBox: React.FC<Props> = ({ ask, hint }) => {
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      setAnswer(await ask(question.trim()));
    } catch (err) {
      setAnswer(null);
      setError(err instanceof ApiError ? err.detail : 'Không gửi được câu hỏi.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="space-y-3 rounded-2xl border border-[#FFE0EC] bg-white p-4">
      <h3 className="text-sm font-extrabold text-[#5B2B3F]">Hỏi trợ lý báo cáo</h3>
      <p className="text-xs text-[#8B6275]">{hint}</p>
      <form onSubmit={submit} className="flex gap-2">
        <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500}
          aria-label="Câu hỏi cho trợ lý báo cáo" placeholder="Ví dụ: Lớp tôi còn bao nhiêu điểm chờ duyệt?"
          className="min-w-0 flex-1 rounded-xl border border-[#FFCCD9] px-3 py-2 text-sm" />
        <button type="submit" disabled={busy || !question.trim()}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#FF6FA5] px-3 py-2 text-xs font-bold text-white disabled:opacity-50">
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <Send className="h-3.5 w-3.5" aria-hidden="true" />}
          Gửi
        </button>
      </form>
      <ErrorNote message={error} />
      {answer && (
        <div role="status" className={`rounded-xl border p-3 text-sm ${answer.refused ? 'border-[#F5BFC8] bg-[#FFE9EC] text-[#A12B3F]' : 'border-[#FFE0EC] bg-[#FFF5F9] text-[#5B2B3F]'}`}>
          <p>{answer.answer}</p>
          {answer.refused && <p className="mt-1 text-[11px]">Yêu cầu bị từ chối và đã ghi vào nhật ký truy cập.</p>}
          {!answer.refused && <p className="mt-1 text-[11px] text-[#8B6275]">{answer.estimate_disclaimer}.</p>}
        </div>
      )}
    </section>
  );
};
