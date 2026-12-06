import React, { useState } from 'react';
import { Loader2, Send } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import type { AssistantAnswer } from '../../types/reports';
import { ErrorNote } from './BandChip';

interface Props {
  ask: (question: string) => Promise<AssistantAnswer>;
  hint: string;
  placeholder: string;
}

// Only these tools return bands; a class list or pending count carries no score, so no estimate disclaimer.
const BAND_TOOLS = new Set(['get_learner_summary', 'get_report']);
const usedBands = (a: AssistantAnswer) => a.tool_calls.some((t) => BAND_TOOLS.has(t.name) && t.outcome === 'ok');

/** Q&A box over the report tools. The server decides what the caller may ask about. */
export const AssistantBox: React.FC<Props> = ({ ask, hint, placeholder }) => {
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
    <section className="space-y-3 rounded-2xl border border-[#F3E3E3] bg-white p-5">
      <h3 className="font-display text-lg font-semibold text-[#45303F]">Hỏi trợ lý báo cáo</h3>
      <p className="text-sm text-[#75606F]">{hint}</p>
      <form onSubmit={submit} className="flex gap-2">
        <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500}
          aria-label="Câu hỏi cho trợ lý báo cáo" placeholder={placeholder}
          className="min-w-0 flex-1 rounded-xl border border-[#F3E3E3] px-3 py-2 text-sm" />
        <button type="submit" disabled={busy || !question.trim()}
          className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-[#C73C78] px-4 py-2 text-sm font-semibold text-white hover:bg-[#A8305F] disabled:opacity-50">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Send className="h-4 w-4" aria-hidden="true" />}
          Gửi
        </button>
      </form>
      <ErrorNote message={error} />
      {answer && (
        <div role="status" className={`rounded-xl border p-3 text-sm ${answer.refused ? 'border-rose-200 bg-rose-50 text-rose-700' : 'border-[#F3E3E3] bg-[#FFF5F8] text-[#45303F]'}`}>
          <p>{answer.answer}</p>
          {answer.refused && <p className="mt-1 text-xs">Yêu cầu bị từ chối và đã ghi vào nhật ký truy cập.</p>}
          {!answer.refused && usedBands(answer) && <p className="mt-1 text-xs text-[#75606F]">{answer.estimate_disclaimer}.</p>}
        </div>
      )}
    </section>
  );
};
