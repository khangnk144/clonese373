import type {
  BankItemView,
  HealthStatus,
  Mode,
  SessionSummary,
  LexisCandidates,
  SrsAddCardInput,
  SrsAddedCard,
  SrsCard,
  SrsNext,
  SrsReviewResult,
  SrsTopicResult,
  SrsStats,
  SessionView,
  StepResult,
  TraceEvent,
} from '../types';
import type { WritingAttempt, WritingAttemptResult, WritingItemView } from '../types/usecases';

/** Thrown for every non-2xx response (status 0 = server unreachable). */
export class ApiError extends Error {
  status: number;
  detail: string;
  /** Present on 502: the session as saved by the server (answer already persisted). */
  session?: SessionView;
  /** UC-06: tiến trình agent của request thất bại, nếu máy chủ trả về. */
  runId?: string;
  /** UC-02 502: the attempt as saved by the server (essay kept, retry possible). */
  attempt?: WritingAttempt;
  /** Machine-readable error code from the response body, when it is a string. */
  code?: string;
  /** Parsed JSON error body (extra fields such as `envelope` or `missing`). */
  body?: unknown;

  constructor(status: number, detail: string, session?: SessionView, runId?: string, attempt?: WritingAttempt) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.session = session;
    this.runId = runId;
    this.attempt = attempt;
  }
}

function extractDetail(body: unknown, fallback: string): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === 'string' && detail) return detail;
    if (detail !== undefined) return JSON.stringify(detail);
  }
  return fallback;
}

/** Window event fired when a non-auth request gets 401 (session expired): AuthGate returns to login. */
export const AUTH_EXPIRED_EVENT = 'auth:expired';

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, init);
  } catch {
    throw new ApiError(0, 'Không kết nối được máy chủ. Hãy kiểm tra kết nối mạng rồi thử lại.');
  }

  if (res.status === 204) return undefined as T;

  let body: unknown = null;
  const raw = await res.text();
  if (raw) {
    try {
      body = JSON.parse(raw);
    } catch {
      body = null;
    }
  }

  if (res.status === 401 && !path.startsWith('/api/auth/') && typeof window !== 'undefined') {
    window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
  }

  if (!res.ok) {
    const session =
      body && typeof body === 'object' && 'session' in body
        ? ((body as { session?: SessionView }).session ?? undefined)
        : undefined;
    const runId =
      body && typeof body === 'object' && typeof (body as { run_id?: unknown }).run_id === 'string'
        ? (body as { run_id: string }).run_id
        : undefined;
    const attempt =
      body && typeof body === 'object' && 'attempt' in body
        ? ((body as { attempt?: WritingAttempt }).attempt ?? undefined)
        : undefined;
    const err = new ApiError(res.status, extractDetail(body, `Lỗi máy chủ (HTTP ${res.status}).`), session, runId, attempt);
    if (body && typeof body === 'object') {
      const code = (body as { code?: unknown }).code;
      if (typeof code === 'string') err.code = code;
      err.body = body;
    }
    throw err;
  }
  return body as T;
}

export const jsonPost = (body?: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
});

const key = (k: string) => encodeURIComponent(k);

export const api = {
  health: () => request<HealthStatus>('/api/health'),
  listBank: () => request<BankItemView[]>('/api/bank'),
  listSessions: () => request<SessionSummary[]>('/api/sessions'),
  createSession: (item_id: string, mode: Mode) =>
    request<SessionView>('/api/sessions', jsonPost({ item_id, mode })),
  getSession: (k: string) => request<SessionView>(`/api/sessions/${key(k)}`),
  deleteSession: (k: string) => request<void>(`/api/sessions/${key(k)}`, { method: 'DELETE' }),
  submitAnswer: (k: string, text: string) =>
    request<StepResult>(`/api/sessions/${key(k)}/answer`, jsonPost({ text })),
  retry: (k: string) => request<StepResult>(`/api/sessions/${key(k)}/retry`, jsonPost()),
  beginPart2: (k: string) => request<SessionView>(`/api/sessions/${key(k)}/begin-part2`, jsonPost()),
  /** Raw Python Session JSON text, as exported by exportUrl. */
  importSession: (rawJson: string) =>
    request<SessionView>('/api/sessions/import', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: rawJson,
    }),
  trace: (k: string) => request<TraceEvent[]>(`/api/sessions/${key(k)}/trace`),
  exportUrl: (k: string) => `/api/sessions/${key(k)}/export`,

  // UC-06: ôn từ vựng SRS. Lịch ôn và chấm điểm do máy chủ tính; UI chỉ hiển thị.
  srsStats: () => request<SrsStats>('/api/srs/stats'),
  srsCards: () => request<SrsCard[]>('/api/srs/cards'),
  srsAddCard: (input: SrsAddCardInput) => request<SrsAddedCard>('/api/srs/cards', jsonPost(input)),
  srsDeleteCard: (id: string) => request<void>(`/api/srs/cards/${key(id)}`, { method: 'DELETE' }),
  srsNext: () => request<SrsNext>('/api/srs/review/next'),
  srsReview: (card_id: string, kind: 'fill' | 'use', answer: string) =>
    request<SrsReviewResult>('/api/srs/review', jsonPost({ card_id, kind, answer })),
  srsFlashcardReview: (card_id: string, rating: 'easy' | 'medium' | 'hard' | 'known') =>
    request<{ card: SrsCard }>('/api/srs/flashcards/review', jsonPost({ card_id, rating })),
  srsSuggestTopic: (topic: string) =>
    request<SrsTopicResult>('/api/srs/topic/suggest', jsonPost({ topic })),
  srsTrace: (runId: string) => request<TraceEvent[]>(`/api/srs/trace/${key(runId)}`),

  // UC-02: chấm Writing. Band, cờ và vị trí trích dẫn do máy chủ tính; UI chỉ hiển thị.
  writingBank: () => request<WritingItemView[]>('/api/writing/bank'),
  writingSubmit: (item_id: string, essay: string) =>
    request<WritingAttemptResult>('/api/writing/attempts', jsonPost({ item_id, essay })),
  writingRetry: (id: string) =>
    request<WritingAttemptResult>(`/api/writing/attempts/${key(id)}/retry`, jsonPost()),
  writingLexisCandidates: (id: string) =>
    request<LexisCandidates>(`/api/writing/attempts/${key(id)}/lexis-candidates`),
  sessionLexisCandidates: (k: string) =>
    request<LexisCandidates>(`/api/sessions/${key(k)}/lexis-candidates`),
  writingTrace: (id: string) => request<TraceEvent[]>(`/api/writing/attempts/${key(id)}/trace`),

  // Optional voice answer: the raw recording is the body; the server forwards it and keeps nothing.
  transcribeSpeech: (audio: Blob) =>
    request<{ text: string }>('/api/speech/transcribe', {
      method: 'POST',
      headers: { 'Content-Type': audio.type || 'audio/webm' },
      body: audio,
    }),
};
