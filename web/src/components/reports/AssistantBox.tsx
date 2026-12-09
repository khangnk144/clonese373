import React, { useState } from 'react';
import { ArrowUp, Loader2, Plus } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import type { AssistantAnswer } from '../../types/reports';
import { PippiMascot } from '../PippiMascot';
import { AnswerText } from './AnswerText';
import { ErrorNote } from './BandChip';

interface Props {
  ask: (question: string) => Promise<AssistantAnswer>;
  hint?: string;
  placeholder: string;
  suggestions?: readonly string[];
}

const BAND_TOOLS = new Set(['get_learner_summary', 'get_report']);
const usedBands = (answer: AssistantAnswer) =>
  answer.tool_calls.some((tool) => BAND_TOOLS.has(tool.name) && tool.outcome === 'ok');

const DEFAULT_SUGGESTIONS = [
  'Tóm tắt tiến độ gần đây',
  'Điểm nào cần chú ý?',
  'Gợi ý bước học tiếp theo',
];

/** Chat-style Q&A over the report tools. The server decides what the caller may ask about. */
export const AssistantBox: React.FC<Props> = ({
  ask,
  hint,
  placeholder,
  suggestions = DEFAULT_SUGGESTIONS,
}) => {
  const [question, setQuestion] = useState('');
  const [currentQuestion, setCurrentQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);

  const send = async (rawQuestion: string) => {
    const trimmed = rawQuestion.trim();
    if (!trimmed || busy) return;
    setCurrentQuestion(trimmed);
    setQuestion('');
    setAnswer(null);
    setError(null);
    setBusy(true);
    try {
      setAnswer(await ask(trimmed));
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không gửi được câu hỏi.');
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    void send(question);
  };

  const reset = () => {
    setQuestion('');
    setCurrentQuestion('');
    setAnswer(null);
    setError(null);
  };

  return (
    <section className="flex min-h-[560px] min-w-0 flex-col overflow-hidden rounded-2xl border border-[#F3E3E3] bg-white shadow-sm">
      <header className="flex items-center justify-between gap-3 border-b border-[#F3E3E3] px-4 py-3">
        <div className="min-w-0">
          <h3 className="truncate font-display text-base font-semibold text-[#45303F]">Trợ lý báo cáo</h3>
          <p className="text-xs text-[#75606F]">Hỏi về tiến độ học tập</p>
        </div>
        <button
          type="button"
          onClick={reset}
          disabled={busy}
          className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1.5 text-sm font-medium text-[#75606F] transition-colors hover:bg-[#FFF5F8] hover:text-[#C73C78] disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Tạo mới
        </button>
      </header>

      <div
        aria-live="polite"
        className={`flex min-h-0 flex-1 flex-col bg-[linear-gradient(180deg,#FCFEFD,#F8FBFA)] p-4 sm:p-5 ${
          currentQuestion ? 'items-stretch justify-start' : 'items-center justify-center'
        }`}
      >
        {!currentQuestion ? (
          <div className="mx-auto flex w-full max-w-sm flex-col items-center text-center">
            <PippiMascot mood="waving" size={76} />
            <h4 className="mt-2 font-display text-lg font-bold text-[#45303F]">Mình có thể giúp gì?</h4>
            <p className="mt-1 text-sm text-[#75606F]">
              Hỏi về điểm số hoặc chọn một gợi ý để bắt đầu.
            </p>
            {hint && <p className="mt-2 text-xs text-[#75606F]">{hint}</p>}
            <div className="mt-5 grid w-full gap-2">
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => void send(suggestion)}
                  disabled={busy}
                  className="flex items-center justify-between gap-3 rounded-xl bg-[#F2F7F5] px-3.5 py-3 text-left text-sm font-medium text-[#45303F] transition-colors hover:bg-[#E9F2EE] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <span>{suggestion}</span>
                  <ArrowUp className="h-4 w-4 shrink-0 rotate-45 text-[#75606F]" aria-hidden="true" />
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="flex w-full flex-col gap-4">
            <p className="ml-auto max-w-[90%] rounded-2xl rounded-br-md bg-[#C73C78] px-4 py-3 text-sm text-white">
              {currentQuestion}
            </p>
            <div className="flex items-start gap-2.5">
              <PippiMascot mood="thinking" size={40} className="shrink-0" />
              <div className="min-w-0 flex-1">
                {busy ? (
                  <p role="status" className="flex items-center gap-2 rounded-2xl bg-white px-4 py-3 text-sm text-[#75606F]">
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    Đang xem dữ liệu…
                  </p>
                ) : answer ? (
                  <div
                    role="status"
                    className={`rounded-2xl rounded-tl-md border p-4 text-sm ${
                      answer.refused
                        ? 'border-rose-200 bg-rose-50 text-rose-700'
                        : 'border-[#F3E3E3] bg-white text-[#45303F]'
                    }`}
                  >
                    <AnswerText text={answer.answer} />
                    {answer.refused && (
                      <p className="mt-2 text-xs">Yêu cầu bị từ chối và đã ghi vào nhật ký truy cập.</p>
                    )}
                    {!answer.refused && usedBands(answer) && (
                      <p className="mt-2 text-xs text-[#75606F]">{answer.estimate_disclaimer}.</p>
                    )}
                  </div>
                ) : null}
                <ErrorNote message={error} />
              </div>
            </div>
          </div>
        )}
      </div>

      <form onSubmit={submit} className="border-t border-[#F3E3E3] bg-white p-3 sm:p-4">
        <div className="rounded-2xl border border-[#F3E3E3] bg-[#F8F9F8] p-3">
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                void send(question);
              }
            }}
            maxLength={500}
            rows={2}
            disabled={busy}
            aria-label="Câu hỏi cho trợ lý báo cáo"
            placeholder={placeholder}
            className="w-full resize-none bg-transparent text-sm text-[#45303F] outline-none placeholder:text-[#8B9A93] disabled:opacity-60"
          />
          <div className="mt-2 flex items-center justify-between gap-2">
            <button
              type="submit"
              disabled={busy || !question.trim()}
              aria-label="Gửi câu hỏi"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#C73C78] text-white transition-colors hover:bg-[#A8305F] disabled:cursor-not-allowed disabled:bg-[#E8DDE2]"
            >
              {busy ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <ArrowUp className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
};
