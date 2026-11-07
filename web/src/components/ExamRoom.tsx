import React, { useState, useEffect, useRef } from 'react';
import { HelpCircle, ShieldAlert, RefreshCw } from 'lucide-react';
import type { Part, SessionView, TraceEvent } from '../types';
import { api, ApiError } from '../services/api-client';
import {
  EXPECTED_EVENTS_MODEL_STEP,
  EXPECTED_EVENTS_PLAIN_STEP,
  expectedLabels,
} from '../services/eventLabels';
import { TTSService } from '../services/ttsService';
import { PippiMascot } from './PippiMascot';
import { AnsweredTurns } from './AnsweredTurns';
import { QuestionCard, MAX_ANSWER_CHARS } from './QuestionCard';
import { CueCardPanel } from './CueCardPanel';
import { AgentStatusPanel } from './AgentStatusPanel';
import { ExamSidebar } from './ExamSidebar';

interface ExamRoomProps {
  session: SessionView;
  onSessionChange: (s: SessionView) => void;
  onBusyChange: (busy: boolean) => void;
  onDraftDirtyChange: (dirty: boolean) => void;
}

const INTROS: Record<'1' | '2' | '3' | 'assessment', string> = {
  '1': "Hi. I'm Pippi, your examiner for Part 1! Let's start with some familiar topics about yourself and your everyday life. Listen carefully, take your time, and speak naturally! 🌸",
  '2': 'Welcome to Part 2! You will have exactly 1 minute to prepare your notes on the cue card, and then 1 to 2 minutes to talk about it. Plan your main points before typing! 🎀',
  '3': "Now let's move to Part 3! We will discuss broader ideas and explore social perspectives connected to the topic. Elaborate your answers with explanations and examples! ✨",
  assessment: 'Thank you! Your answers are with the examiner agent now. The assessment will appear when it is finished. 📝',
};

const partKey = (part: Part): '1' | '2' | '3' | 'assessment' =>
  part === 'part1' ? '1' : part === 'part2_prepare' || part === 'part2' ? '2' : part === 'part3' ? '3' : 'assessment';

const PART_TITLES: Record<string, string> = {
  '1': 'Part 1 · Giới thiệu & Làm quen',
  '2': 'Part 2 · Kể câu chuyện (Cue Card)',
  '3': 'Part 3 · Thảo luận mở rộng & Đào sâu',
  assessment: 'Đánh giá bài thi',
};

const PENDING_NOTES: Record<string, string> = {
  next_question: 'Câu trả lời của bạn đã được lưu nhưng agent chưa tạo được câu hỏi tiếp theo.',
  assess: 'Câu trả lời của bạn đã được lưu nhưng agent chưa hoàn tất bước đánh giá.',
};

export const ExamRoom: React.FC<ExamRoomProps> = ({
  session,
  onSessionChange,
  onBusyChange,
  onDraftDirtyChange,
}) => {
  const [draft, setDraft] = useState('');
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [lastEvents, setLastEvents] = useState<TraceEvent[]>([]);
  const [highlight, setHighlight] = useState(false);
  const [showTip, setShowTip] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const [blockedNotice, setBlockedNotice] = useState(false); // for the submit just made only
  const [needsSync, setNeedsSync] = useState(false); // a failed step could not be reconciled
  const sidRef = useRef(session.session_id);
  sidRef.current = session.session_id;

  // Elapsed time is display-only, derived from created_at.
  const clockRunning = session.part !== 'assessment' && session.part !== 'completed';
  useEffect(() => {
    if (!clockRunning) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [clockRunning]);
  const elapsed = clockRunning
    ? Math.max(0, now / 1000 - session.created_at)
    : session.elapsed_seconds;

  useEffect(() => onDraftDirtyChange(draft.trim().length > 0), [draft, onDraftDirtyChange]);
  useEffect(() => onBusyChange(waiting), [waiting, onBusyChange]);
  useEffect(
    () => () => {
      onBusyChange(false);
      onDraftDirtyChange(false);
      TTSService.stop();
    },
    [onBusyChange, onDraftDirtyChange]
  );

  const key = partKey(session.part);
  const pending = session.pending_action;
  const canRetry = !needsSync && (error?.status === 502 || pending !== null || session.part === 'assessment');
  const awaitingAnswer =
    (session.part === 'part1' || session.part === 'part2' || session.part === 'part3') &&
    session.current_question !== null &&
    pending === null &&
    !needsSync;
  const modelStepNext =
    session.part === 'part3' ||
    session.part === 'assessment' ||
    (session.part === 'part2' && session.mode === 'full') ||
    session.progress.answered + 1 >= session.progress.total;
  const expected = expectedLabels(modelStepNext ? EXPECTED_EVENTS_MODEL_STEP : EXPECTED_EVENTS_PLAIN_STEP);

  // After a failed step: adopt the server's saved session so the client never resubmits an
  // answer onto the next question or offers a retry the server would reject.
  const handleFailure = async (err: unknown, sid: string, answersBefore: number) => {
    const apiErr = err instanceof ApiError ? err : new ApiError(0, 'Có lỗi không xác định.');
    let fresh: SessionView | undefined = apiErr.session;
    if (!fresh) {
      try {
        fresh = await api.getSession(sid);
      } catch {
        if (sidRef.current === sid) setNeedsSync(true);
      }
    }
    if (sidRef.current !== sid) return;
    if (fresh) {
      if (fresh.answers.length > answersBefore) setDraft('');
      onSessionChange(fresh);
    }
    setError(apiErr);
  };

  const runStep = async (
    step: () => Promise<{ session: SessionView; events: TraceEvent[] }>,
    isSubmit = false
  ) => {
    const sid = session.session_id;
    const before = session.answers.length;
    setWaiting(true);
    setError(null);
    setBlockedNotice(false);
    try {
      const result = await step();
      if (sidRef.current !== sid) return;
      setLastEvents(result.events);
      const grew = result.session.answers.length > before;
      // A guardrail-blocked submit returns the session unchanged: keep the draft and say why.
      if (grew) setDraft('');
      if (isSubmit) {
        setBlockedNotice(
          !grew || result.events.some((e) => e.event === 'guardrail' && e.rule === 'no_future_question_preview')
        );
      }
      onSessionChange(result.session);
    } catch (err) {
      await handleFailure(err, sid, before);
    } finally {
      if (sidRef.current === sid) setWaiting(false);
    }
  };

  const syncSession = async () => {
    const sid = session.session_id;
    setWaiting(true);
    try {
      const fresh = await api.getSession(sid);
      if (sidRef.current !== sid) return;
      if (fresh.answers.length > session.answers.length) setDraft('');
      setNeedsSync(false);
      setError(null);
      onSessionChange(fresh);
    } catch (err) {
      if (sidRef.current === sid && err instanceof ApiError) setError(err);
    } finally {
      if (sidRef.current === sid) setWaiting(false);
    }
  };

  const submit = () => {
    const text = draft.trim();
    if (!text || text.length > MAX_ANSWER_CHARS || waiting) return;
    if (needsSync) return;
    void runStep(() => api.submitAnswer(session.session_id, text), true);
  };

  const retry = () => !needsSync && void runStep(() => api.retry(session.session_id));

  const beginPart2 = async () => {
    const sid = session.session_id;
    setWaiting(true);
    setError(null);
    try {
      const fresh = await api.beginPart2(sid);
      if (sidRef.current === sid) onSessionChange(fresh);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : new ApiError(0, 'Có lỗi không xác định.');
      if (apiErr.status === 409) {
        // A step is already running for this session: show it and adopt the saved state.
        await api.getSession(sid).then((fresh) => sidRef.current === sid && onSessionChange(fresh)).catch(() => undefined);
      }
      if (sidRef.current === sid) setError(apiErr);
    } finally {
      if (sidRef.current === sid) setWaiting(false);
    }
  };

  // The error banner belongs to the shown session only.
  useEffect(() => {
    setError(null);
    setLastEvents([]);
    setDraft('');
    setBlockedNotice(false);
    setNeedsSync(false);
  }, [session.session_id]);

  const showCue = session.part === 'part2_prepare' || session.part === 'part2';
  const nonRetryError = error && error.status !== 502 ? error : null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-6">
          {/* Toolbar */}
          <div className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] flex flex-wrap items-center justify-between gap-3 shadow-xs">
            <span className="font-bold text-sm text-[#5B2B3F] flex items-center gap-1.5">
              <span className="text-base">🌸</span>
              <span>{PART_TITLES[key]}</span>
            </span>
            <div className="flex items-center gap-2 relative">
              <label className="flex items-center gap-2 text-xs font-semibold text-[#5B2B3F] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={highlight}
                  onChange={(e) => setHighlight(e.target.checked)}
                  className="rounded border-[#FFB8D2] text-[#FF6FA5] focus:ring-[#FF6FA5] cursor-pointer"
                />
                <span>Highlight nội dung</span>
              </label>
              <button
                type="button"
                onClick={() => setShowTip(!showTip)}
                className="text-[#8B6275] hover:text-[#5B2B3F] p-0.5 rounded-full"
                title="Thông tin về Highlight"
              >
                <HelpCircle className="w-3.5 h-3.5" />
              </button>
              {showTip && (
                <div className="absolute right-0 top-8 z-30 w-64 p-3 bg-white border border-[#FFE0EC] rounded-xl shadow-md text-[11px] text-[#5B2B3F] space-y-1 animate-fade-in">
                  <p className="font-bold text-[#E04A86]">Chế độ Highlight Pastel:</p>
                  <p>Tô nhẹ câu hỏi và cue card để bạn dễ rà soát dàn ý.</p>
                </div>
              )}
            </div>
          </div>

          {/* Pippi */}
          <div className="stationery-card-soft rounded-2xl p-4 sm:p-5 flex items-start gap-4 border border-[#FFE0EC]">
            <div className="flex-shrink-0">
              <PippiMascot mood={key === '2' || key === 'assessment' ? 'thinking' : 'speaking'} size={72} />
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-bold text-xs text-[#E04A86] uppercase tracking-wider font-mono">
                  Giám khảo Pippi
                </span>
                <span className="text-[10px] bg-white px-2 py-0.5 rounded-full border border-[#FFCCD9] text-[#8B6275]">
                  Examiner Note
                </span>
              </div>
              <p className="text-xs sm:text-sm text-[#5B2B3F] leading-relaxed italic">"{INTROS[key]}"</p>
            </div>
          </div>

          {blockedNotice && (
            <div className="p-3 bg-[#FFFDF7] border border-[#FFE499] rounded-2xl text-xs text-[#A66300] flex items-start gap-2.5" role="note">
              <ShieldAlert className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
              <span>
                Yêu cầu xem trước câu hỏi sau đã bị chặn theo quy tắc của phiên thi. Hãy trả lời câu hỏi hiện tại.
              </span>
            </div>
          )}

          <AnsweredTurns answers={session.answers} />

          {showCue && (
            <CueCardPanel session={session} highlight={highlight} busy={waiting} onBeginPart2={beginPart2} />
          )}

          {awaitingAnswer && session.current_question !== null && (
            <QuestionCard
              question={session.current_question}
              number={session.answers.length + 1}
              part={Number(key) as 1 | 2 | 3}
              highlight={highlight}
              draft={draft}
              onDraftChange={setDraft}
              disabled={waiting || needsSync}
              hideQuestionText={session.part === 'part2'}
              onSubmit={submit}
            />
          )}

          {session.bank_verification === 'pending_human_review' && (
            <p className="text-[11px] text-[#A66300] bg-[#FFFDF7] border border-[#FFE499] rounded-xl px-3 py-2">
              Bộ đề nháp do AI biên soạn, đang chờ nhóm rà soát
            </p>
          )}

          {needsSync && !waiting && (
            <div className="p-3 bg-[#FFFDF7] border border-[#FFE499] rounded-2xl text-xs text-[#A66300] flex items-center justify-between gap-3">
              <span>Chưa đồng bộ được trạng thái phiên với máy chủ. Hãy tải lại trước khi tiếp tục.</span>
              <button
                onClick={() => void syncSession()}
                className="px-3 py-1.5 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] text-white font-bold flex items-center gap-1.5 cursor-pointer flex-shrink-0"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Tải lại phiên</span>
              </button>
            </div>
          )}

          {nonRetryError && !waiting && (
            <div className="p-3 bg-[#FFF0F2] border border-[#FFB8C6] rounded-2xl text-xs text-red-800" role="alert">
              {nonRetryError.detail}
            </div>
          )}

          <AgentStatusPanel
            waiting={waiting}
            expectedLabels={expected}
            lastEvents={lastEvents}
            errorDetail={error?.status === 502 ? error.detail : null}
            canRetry={canRetry}
            pendingNote={pending ? PENDING_NOTES[pending] : null}
            onRetry={retry}
          />
        </div>

        <ExamSidebar session={session} elapsedSeconds={elapsed} />
      </div>
    </div>
  );
};
