import { useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowLeft,
  BookOpen,
  ChevronRight,
  CircleAlert,
  Clock,
  Headphones,
  Mic,
  Pause,
  PenLine,
  Play,
  RotateCcw,
  Send,
} from "lucide-react";
import { AnnotatedText as Annotated, type Mark } from "../mock/AnnotatedText";
import { QuestionGroupView } from "../mock-questions/QuestionGroupView";
import type { QuestionGroup } from "../mock-questions/types";
import { PippiMascot } from "../PippiMascot";
import { VoiceRecordButton } from "../voice-record-button";
import { WritingDiagramFigure } from "../writing/WritingDiagramFigure";
import type { WritingFigureData } from "../../types/writing";
import { ListeningTrack, audioKey } from "./ListeningTrack";
import { MockWritingTaskResults, type MockWritingTask } from "./MockWritingTaskResults";
import { countWords } from "../placement/placementLabels";
import "./mock-exam.css";
import { useAuth } from "../auth/AuthGate";

const mockBanner = new URL("../../assets/mock-banner.png", import.meta.url).href;

type Question = {
  heading?: string;
  task_instruction?: string;
  topic: string;
  group: string;
  material: string;
  question_text: string;
  options?: string[];
  audio?: string;
  charts?: WritingFigureData[];
  question_id?: string;
  question_type?: string;
};
type PaperStatus = { number: number; ready: boolean; why: string };
type Exam = {
  id: string;
  number: number;
  skill: string;
  revision: number;
  cursor: number;
  remaining: number;
  paused: boolean;
  audio_progress: Record<string, number>;
  questions: Question[];
  /** Layout of the open Reading/Listening section; absent in exams saved before question groups. */
  question_groups?: QuestionGroup[];
  answers: Record<string, string>;
  marks: Mark[];
  pending: string[];
  /** Why a section is still pending: timeout | model_not_configured | model_error. */
  pending_reasons?: Record<string, string>;
  /** A null score is hidden until a teacher reviews it. */
  scores: Record<string, number | null>;
  score_status?: Record<string, { band_source: string; label: string }>;
  /** Writing per task (bands null while the section band is hidden). */
  task_scores?: Record<string, MockWritingTask[]>;
  overall: number | null;
  disclaimer?: string;
  /** True when some items of this paper have no recorded approval. */
  draft_items?: boolean;
  messages: string[][];
  summary?: Record<string, unknown>;
  compaction_count?: number;
};
const DISCLAIMER_TEXT =
  "Điểm ước lượng do AI chấm, chỉ dùng để luyện tập, không thay thế điểm thi chính thức.";
const DRAFT_BADGE = "Đề nháp — chưa được nhóm duyệt";
const REASON_TEXT: Record<string, string> = {
  timeout: "Máy chấm phản hồi quá lâu; hệ thống sẽ tự thử lại.",
  model_not_configured: "Máy chấm chưa được cấu hình; liên hệ người quản trị.",
  model_error: "Máy chấm gặp lỗi; hệ thống sẽ tự thử lại.",
};
const PENDING_REVIEW = "Đang chờ giáo viên duyệt";
// Saved-exam pointer per account: one browser can be shared by several learners.
const key = (user: string, n: number) => `mock-exam-bank-v2-${user}-${n}`;
// Pointer written before it was per account; it may belong to another learner.
const legacyKey = (n: number) => "mock-exam-bank-v2-" + n;
async function api(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<Exam> {
  const response = await fetch("/api/mock/" + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok && typeof payload?.detail === "string")
    throw new Error(payload.detail);
  if (!response.ok || !payload || typeof payload.id !== "string") {
    throw new Error(
      `Máy chủ thi thử chưa phản hồi đúng (mã lỗi HTTP ${response.status}). Hãy thử lại sau.`,
    );
  }
  return payload;
}

export function UC09LongMockTest({ onNavigateHome }: { onNavigateHome?: () => void } = {}) {
  const { user, isAuthenticated, promptLogin } = useAuth();
  const userId = user?.user_id ?? "";
  const savedId = (n: number) =>
    localStorage.getItem(key(userId, n)) ?? localStorage.getItem(legacyKey(n));
  const [, refresh] = useState(0);
  const [exam, render] = useState<Exam | null>(null),
    current = useRef<Exam | null>(null);
  const [error, setError] = useState(""),
    [busy, lock] = useState(false),
    [confirm, ask] = useState(false),
    [message, setMessage] = useState("");
  const [papers, setPapers] = useState<PaperStatus[]>([]);
  const queue = useRef<Promise<void>>(Promise.resolve());
  const generation = useRef(0);
  function show(s: Exam | null) {
    current.current = s;
    render(s);
  }
  function update(patch: Partial<Exam>) {
    const s = current.current;
    if (!s) return;
    const next = { ...s, ...patch };
    localStorage.setItem(
      "mock-draft-" + s.id,
      JSON.stringify({
        skill: s.skill,
        revision: s.revision,
        cursor: next.cursor,
        answers: next.answers,
        marks: next.marks,
      }),
    );
    show(next);
  }
  function save(submit = false, timerAction?: "pause" | "resume") {
    const epoch = generation.current;
    const work = queue.current.then(async () => {
      const s = current.current;
      if (!s || epoch !== generation.current || s.skill === "done") return;
      if (s.paused && timerAction !== "resume") return;
      const result = await api(s.id, "PUT", {
        revision: s.revision,
        skill: s.skill,
        cursor: s.cursor,
        answers: s.answers,
        marks: s.marks,
        confirm_submit: submit,
        timer_action: timerAction,
        audio_progress:
          s.skill === "listening"
            ? Object.fromEntries(
                [...new Set(s.questions.map((q) => q.group))].map((group) => [
                  group,
                  Math.max(
                    s.audio_progress[group] || 0,
                    Number(localStorage.getItem(audioKey(s.id, group))) || 0,
                  ),
                ]),
              )
            : {},
      });
      if (epoch !== generation.current || !current.current) return;
      const edited = current.current !== s;
      if (!edited || submit) localStorage.removeItem("mock-draft-" + s.id);
      show(
        edited && !submit
          ? {
              ...current.current,
              revision: result.revision,
              remaining: result.remaining,
              paused: result.paused,
              pending: result.pending,
              pending_reasons: result.pending_reasons,
            }
          : result,
      );
      if (edited && !submit && current.current) update({});
      setError("");
    });
    queue.current = work.catch((e) => setError(String(e.message || e)));
    return work;
  }
  useEffect(() => {
    if (!exam?.id) return;
    const tick = window.setInterval(() => {
      const s = current.current;
      if (!s) return;
      if (s.skill !== "done") {
        void save().catch(() => {});
      } else if (s.pending.length) {
        void api(s.id)
          .then((r) => {
            if (current.current?.id === r.id) show(r);
          })
          .catch((e) => setError(e.message));
      }
    }, 1000);
    return () => clearInterval(tick);
  }, [exam?.id]);
  useEffect(() => {
    if (exam) return;
    fetch("/api/mock/papers")
      .then((r) => (r.ok ? r.json() : []))
      .then((list) => Array.isArray(list) && setPapers(list))
      .catch(() => setPapers([]));
  }, [exam]);
  async function open(n: number) {
    lock(true);
    setError("");
    try {
      const own = localStorage.getItem(key(userId, n));
      const legacy = own ? null : localStorage.getItem(legacyKey(n));
      let s: Exam;
      if (own) s = await api(own + "/reopen", "POST");
      else if (legacy) {
        // Another learner's exam answers 404: start this learner's own paper instead.
        s = await api(legacy + "/reopen", "POST").catch(() => api("papers/" + n, "POST"));
        if (s.id === legacy) localStorage.removeItem(legacyKey(n));
      } else s = await api("papers/" + n, "POST");
      localStorage.setItem(key(userId, n), s.id);
      const draft = JSON.parse(
        localStorage.getItem("mock-draft-" + s.id) || "null",
      );
      if (draft?.skill === s.skill && draft.revision === s.revision)
        s = {
          ...s,
          answers: draft.answers,
          marks: draft.marks,
          cursor: draft.cursor,
        };
      show(s);
    } catch (e) {
      setError(String(e));
    } finally {
      lock(false);
    }
  }
  async function restart(n: number, ready: boolean) {
    const id = savedId(n);
    if (!id) return;
    const ok = window.confirm(
      `Bỏ bài đang làm dở của Bài thi thử ${n} và làm lại từ đầu?
` +
        "Câu trả lời, bài viết và ghi chú của lần làm này sẽ bị xóa vĩnh viễn.",
    );
    if (!ok) return;
    lock(true);
    setError("");
    try {
      const response = await fetch("/api/mock/" + encodeURIComponent(id), { method: "DELETE" });
      // 404: already gone (expired, or a pointer left by another account) — just forget it.
      if (!response.ok && response.status !== 404) {
        const payload = await response.json().catch(() => null);
        throw new Error(payload?.detail || `Không xóa được bài cũ (HTTP ${response.status}).`);
      }
      localStorage.removeItem(key(userId, n));
      if (localStorage.getItem(legacyKey(n)) === id) localStorage.removeItem(legacyKey(n));
      localStorage.removeItem("mock-draft-" + id);
    } catch (e) {
      setError(String((e as Error).message || e));
      lock(false);
      return;
    }
    lock(false);
    if (ready) await open(n);
    else refresh((x) => x + 1);
  }
  const warn = error && <p role="alert">{error}</p>;
  if (!exam)
    return (
      <section className="mock mock-lobby">
        <img
          className="mock-lobby-banner"
          src={mockBanner}
          alt="Không gian học tập cho kỳ thi thử IELTS"
          loading="lazy"
          decoding="async"
        />
        <div className="mock-lobby-content">
          <nav className="mock-lobby-breadcrumb" aria-label="Vị trí trang">
            <ol>
              <li>
                {onNavigateHome ? (
                  <a
                    className="mock-lobby-home-link"
                    href="/"
                    onClick={(event) => {
                      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                      event.preventDefault();
                      onNavigateHome();
                    }}
                  >
                    Trang chủ
                  </a>
                ) : (
                  "Trang chủ"
                )}
              </li>
              <li aria-hidden="true"><ChevronRight className="h-4 w-4" /></li>
              <li aria-current="page">Thi thử 4 kỹ năng</li>
            </ol>
          </nav>
          <section className="mock-lobby-hero">
            <div className="mock-lobby-intro">
              <span className="mock-lobby-kicker">
                <BookOpen aria-hidden className="h-4 w-4" />
                Thư viện đề thi
              </span>
              <h1>Thi thử IELTS Academic</h1>
              <p className="mock-lead">
                Luyện trọn bộ bốn kỹ năng theo format IELTS Academic. Chọn một đề để bắt đầu hành trình của bạn.
              </p>
              <div className="mock-lobby-stats" aria-label="Thông tin bài thi">
                <span><BookOpen aria-hidden className="h-4 w-4" />4 kỹ năng</span>
                <span><Clock aria-hidden className="h-4 w-4" />175 phút</span>
                <span><Play aria-hidden className="h-4 w-4" />3 đề thi</span>
              </div>
              <a className="mock-btn mock-lobby-cta" href="#mock-catalog">
                Chọn đề thi <ArrowDown aria-hidden className="h-4 w-4" />
              </a>
            </div>
            <div className="mock-lobby-art" aria-hidden="true">
              <PippiMascot mood="thinking" size={180} />
            </div>
          </section>
          <div className="mock-catalog-heading">
            <h2>Chọn bài thi thử</h2>
            <p>Ba đề thi đầy đủ, mỗi đề gồm bốn kỹ năng và kéo dài 175 phút.</p>
          </div>
          <div id="mock-catalog" className="mock-catalog">
          {[1, 2, 3].map((n) => {
            // A paper still being written cannot be started, but a saved exam on it can resume.
            const resumable = Boolean(savedId(n));
            const status = papers.find((p) => p.number === n);
            const writing = status && !status.ready && !resumable;
            return (
              <article key={n} className="mock-paper">
                <h2>Bài thi thử {n}</h2>
                <ul className="mock-skills" aria-label="Bốn kỹ năng">
                  <li><Headphones aria-hidden className="h-4 w-4" />Listening</li>
                  <li><BookOpen aria-hidden className="h-4 w-4" />Reading</li>
                  <li><PenLine aria-hidden className="h-4 w-4" />Writing</li>
                  <li><Mic aria-hidden className="h-4 w-4" />Speaking</li>
                </ul>
                <p className="mock-paper-meta">
                  <Clock aria-hidden className="h-4 w-4" />
                  175 phút
                  {resumable && <span className="mock-paper-state">Đang làm dở</span>}
                </p>
                {writing && (
                  <p className="mock-paper-note" role="note" title={status.why}>
                    Đang soạn nội dung, chưa mở thi.
                  </p>
                )}
                <div className="mock-paper-actions">
                  <button
                    className="mock-btn"
                    disabled={busy || Boolean(writing)}
                    onClick={() => {
                      if (!isAuthenticated) {
                        promptLogin("Vui lòng đăng nhập hoặc đăng ký tài khoản để bắt đầu làm bài thi thử.");
                        return;
                      }
                      void open(n);
                    }}
                  >
                    {resumable ? "Tiếp tục" : "Bắt đầu thi"}
                  </button>
                  {resumable && (
                    <button
                      className="mock-btn mock-btn-quiet mock-restart"
                      disabled={busy}
                      onClick={() => void restart(n, Boolean(status?.ready))}
                    >
                      <RotateCcw aria-hidden className="h-4 w-4" />
                      Làm lại từ đầu
                    </button>
                  )}
                </div>
              </article>
            );
          })}
          </div>
        </div>
        {warn}
      </section>
    );
  const s = exam,
    q = s.questions[s.cursor];
  const objective = s.skill === "reading" || s.skill === "listening";
  const groups = Array.from(new Set(s.questions.map((item) => item.group)));
  const indices = s.questions
    .map((_, i) => i)
    .filter((i) => s.questions[i].group === q?.group);
  const grouped = objective && !!s.question_groups?.length;
  const booking = s.skill === "listening" && q?.group === "ls-cooking-class";
  function completion(text: string) {
    const match =
      /^(Complete the (?:notes|form)\. Write (.+?) for the answer\.) (.+)$/.exec(
        text,
      );
    return match ? { rule: match[2], stem: match[3] } : null;
  }
  function jump(i: number) {
    update({ cursor: i });
    void save().catch(() => {});
    requestAnimationFrame(() =>
      document
        .getElementById("mock-item-" + i)
        ?.scrollIntoView({ block: "center" }),
    );
  }
  async function leave() {
    try {
      await save();
      generation.current++;
      show(null);
      ask(false);
    } catch {
      /* keep local edits */
    }
  }
  async function togglePause() {
    lock(true);
    try {
      await save(false, s.paused ? "resume" : "pause");
    } catch {
      /* save exposes the server error */
    } finally {
      lock(false);
    }
  }
  const time = Math.ceil(s.remaining);
  const clock = `${Math.floor(time / 60)}:${String(time % 60).padStart(2, "0")}`;
  const skillName = s.skill[0].toUpperCase() + s.skill.slice(1);
  const active = s.skill !== "done" && !s.paused;
  const partName = q
    ? `${skillName} · ${s.skill === "writing" ? "Task" : "Phần"} ${groups.indexOf(q.group) + 1}`
    : skillName;
  return (
    <section className="mock mock-room">
      <header className="mock-bar">
        <button className="mock-btn mock-btn-quiet" onClick={leave} disabled={busy} aria-label="Danh sách đề">
          <ArrowLeft aria-hidden className="h-4 w-4" />
          <span className="mock-bar-label">Danh sách đề</span>
        </button>
        <h1>
          <span>Bài thi thử {s.number}</span>
          {active && <strong>{partName}</strong>}
        </h1>
        {active && (
          <>
            <strong
              className="mock-timer"
              data-low={time <= 300}
              aria-label={"Thời gian còn lại " + clock}
            >
              <Clock aria-hidden className="h-4 w-4" />
              {clock}
            </strong>
            <button className="mock-btn mock-btn-quiet" disabled={busy} onClick={togglePause}>
              <Pause aria-hidden className="h-4 w-4" />
              Tạm dừng
            </button>
          </>
        )}
      </header>
      {s.draft_items && (
        <p
          className="mock-draft-note"
          role="note"
          title="Một số câu hỏi chưa được người duyệt xác nhận; điểm chỉ để tham khảo."
        >
          <CircleAlert aria-hidden className="h-4 w-4" />
          {DRAFT_BADGE}
        </p>
      )}
      {warn}
      {s.skill === "done" ? (
        <article className="mock-card mock-result">
          <h2>Kết quả bốn kỹ năng</h2>
          <p className="mock-disclaimer">{s.disclaimer ?? DISCLAIMER_TEXT}</p>
          <p className="mock-muted">Speaking dạng văn bản không đánh giá phát âm.</p>
          {["listening", "reading", "writing", "speaking"].map((k) => (
            <div key={k} className="mock-result-row">
              <p>
                <span>{k[0].toUpperCase() + k.slice(1)}</span>
                <b>
                  {s.scores[k] ??
                    (s.score_status?.[k]
                      ? s.score_status[k].label
                      : s.pending.includes(k)
                        ? "Chờ chấm" +
                          (s.pending_reasons?.[k]
                            ? " — " +
                              (REASON_TEXT[s.pending_reasons[k]] ??
                                s.pending_reasons[k])
                            : "")
                        : PENDING_REVIEW)}
                </b>
              </p>
              {k === "writing" && !!s.task_scores?.writing?.length && (
                <MockWritingTaskResults
                  tasks={s.task_scores.writing}
                  section={s.scores.writing ?? null}
                  adjusted={s.score_status?.writing?.band_source === "teacher_adjusted"}
                />
              )}
            </div>
          ))}
          <strong className="mock-overall">
            Overall:{" "}
            {s.overall ??
              (["writing", "speaking"].some(
                (k) => s.score_status?.[k]?.band_source === "pending_review",
              )
                ? PENDING_REVIEW
                : "Chờ đủ bốn điểm")}
          </strong>
          <p className="mock-disclaimer">{s.disclaimer ?? DISCLAIMER_TEXT}</p>
          <div className="mock-actions">
            {!!s.pending.length && (
              <button
                className="mock-btn mock-btn-quiet"
                onClick={() =>
                  api(s.id + "/retry", "POST").catch((e) => setError(e.message))
                }
              >
                <RotateCcw aria-hidden className="h-4 w-4" />
                Thử chấm lại
              </button>
            )}
            <button
              className="mock-btn"
              onClick={() => {
                localStorage.removeItem(key(userId, s.number));
                show(null);
              }}
            >
              Kết thúc và về danh sách
            </button>
          </div>
        </article>
      ) : s.paused ? (
        <article className="mock-card mock-paused">
          <Pause aria-hidden className="h-6 w-6" />
          <h2>Đã tạm dừng · {skillName}</h2>
          <p>Đã lưu bài và thời gian còn lại: {clock}.</p>
          <button className="mock-btn" disabled={busy} onClick={togglePause}>
            <Play aria-hidden className="h-4 w-4" />
            Tiếp tục làm bài
          </button>
        </article>
      ) : (
        <>
          {time <= 300 && (
            <p role="status" className="mock-time-alert">
              {time
                ? "Còn dưới 5 phút. Hãy kiểm tra câu trả lời trước khi nộp."
                : "Đã hết giờ. Vui lòng xác nhận nộp phần thi."}
            </p>
          )}
          <div className={"mock-layout mock-" + s.skill}>
            <article className="mock-panel">
              <h3>{s.skill === "writing" ? `Writing Task ${s.cursor + 1}` : q.topic}</h3>
              {s.skill === "writing" && (
                <Annotated
                  key={q.group}
                  text={q.question_text}
                  target={"q" + s.cursor}
                  marks={s.marks}
                  change={(marks) => update({ marks })}
                />
              )}
              {q.audio && time > 0 && (
                <ListeningTrack
                  key={s.id + q.group}
                  src={q.audio}
                  storageKey={audioKey(s.id, q.group)}
                  saved={s.audio_progress[q.group] || 0}
                  part={groups.indexOf(q.group) + 1}
                />
              )}
              {q.material && (
                <Annotated
                  key={q.group}
                  text={q.material}
                  target={q.group}
                  marks={s.marks}
                  change={(marks) => update({ marks })}
                />
              )}
              {q.charts?.map((c) =>
                c.chart_type === "process" || c.chart_type === "map" ? (
                  <WritingDiagramFigure key={c.title} chart={c} />
                ) : (
                <table key={c.title}>
                  <caption>{c.title}</caption>
                  <thead>
                    <tr>
                      {c.columns.map((x) => (
                        <th key={x}>{x}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {c.rows.map((r, i) => (
                      <tr key={i}>
                        {r.map((x, j) => (
                          <td key={j}>{x}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                ),
              )}
            </article>
            <article className="mock-panel">
              {objective && !grouped && (
                <h3>
                  Phần {groups.indexOf(q.group) + 1} · Câu {indices[0] + 1}–
                  {indices[indices.length - 1] + 1}
                </h3>
              )}
              {grouped && (
                <h3>
                  Phần {groups.indexOf(q.group) + 1} · Câu {indices[0] + 1}–
                  {indices[indices.length - 1] + 1}
                </h3>
              )}
              {grouped &&
                (s.question_groups ?? [])
                  .filter((g) => g.item_id === q.group)
                  .map((g) => (
                    <QuestionGroupView
                      key={g.group_id}
                      ctx={{
                        group: g,
                        questions: s.questions,
                        answers: s.answers,
                        disabled: !time || busy,
                        setAnswers: (patch) =>
                          update({
                            cursor: Number(Object.keys(patch)[0]),
                            answers: { ...current.current!.answers, ...patch },
                          }),
                        commit: () => void save().catch(() => {}),
                        focusQuestion: (i) => {
                          if (current.current?.cursor !== i) update({ cursor: i });
                        },
                        renderText: (text, target) => (
                          <Annotated
                            text={text}
                            target={target}
                            marks={s.marks}
                            change={(marks) => update({ marks })}
                          />
                        ),
                      }}
                    />
                  ))}
              {booking && !q.task_instruction && !grouped && (
                <div className="mock-instructions">
                  <p>Complete the booking form below.</p>
                  <p>
                    Write <strong>ONE WORD AND/OR A NUMBER</strong> for each
                    answer.
                  </p>
                  <h3>Lantern Kitchen Cooking School · Booking form</h3>
                </div>
              )}
              {(grouped ? [] : objective ? indices : [s.cursor]).map((i) => {
                const item = s.questions[i];
                const instruction = item.task_instruction &&
                  (i === indices[0] || s.questions[i - 1].task_instruction !== item.task_instruction)
                  ? <p className="mock-group-rule">{item.task_instruction}</p> : null;
                const note =
                  s.skill === "listening"
                    ? completion(item.question_text)
                    : null;
                if (
                  (item.task_instruction || booking || note) &&
                  item.question_text.includes("______")
                ) {
                  const [before, after] = (
                    note?.stem || item.question_text
                  ).split("______");
                  const heading = booking && !item.task_instruction
                    ? (
                        {
                          0: "Booking details",
                          4: "Fees and dietary requirements",
                          6: "Class and visit details",
                        } as Record<number, string>
                      )[i]
                    : item.heading;
                  const showRule =
                    note &&
                    (i === indices[0] ||
                      completion(s.questions[i - 1].question_text)?.rule !==
                        note.rule);
                  const annotate = (text: string, side: string) => (
                    <Annotated
                      text={text}
                      target={"q" + i + side}
                      marks={s.marks}
                      change={(marks) => update({ marks })}
                    />
                  );
                  return (
                    <div
                      key={s.skill + i}
                      id={"mock-item-" + i}
                      className="mock-form-item"
                    >
                      {instruction}
                      {showRule && (
                        <p className="mock-group-rule">
                          {s.skill === "reading" ? "Complete the sentences. Choose " : "Complete the notes. Write "}<strong>{note.rule}</strong>{" "}
                          {s.skill === "reading" ? "from the passage for each answer." : "for each answer."}
                        </p>
                      )}
                      {heading && <h4>{heading}</h4>}
                      <div className="mock-form-row">
                        {annotate(before, "-before")} <b>{i + 1}</b>
                        <input
                          aria-label={"Trả lời câu " + (i + 1)}
                          disabled={!time || busy}
                          autoComplete="off"
                          value={s.answers[i] || ""}
                          onFocus={() => {
                            if (current.current?.cursor !== i)
                              update({ cursor: i });
                          }}
                          onChange={(e) =>
                            update({
                              cursor: i,
                              answers: {
                                ...current.current!.answers,
                                [i]: e.target.value,
                              },
                            })
                          }
                          onBlur={() => void save().catch(() => {})}
                        />{" "}
                        {after && annotate(after, "-after")}
                      </div>
                    </div>
                  );
                }
                return (
                  <div
                    className="mock-item"
                    id={"mock-item-" + i}
                    key={s.skill + i}
                    onFocus={() => {
                      if (current.current?.cursor !== i) update({ cursor: i });
                    }}
                  >
                    {instruction}
                    {s.skill === "writing" ? <h3>Bài viết của bạn</h3> : <>
                    <strong>Câu {i + 1}</strong>
                    <Annotated
                      text={item.question_text}
                      target={"q" + i}
                      marks={s.marks}
                      change={(marks) => update({ marks })}
                    />
                    </>}
                    <fieldset disabled={!time || busy}>
                      {item.options?.length ? (
                        item.options.map((o) => (
                          <label key={o}>
                            <input
                              type="radio"
                              name={"question-" + i}
                              checked={s.answers[i] === o}
                              onChange={() => {
                                update({
                                  cursor: i,
                                  answers: {
                                    ...current.current!.answers,
                                    [i]: o,
                                  },
                                });
                                void save().catch(() => {});
                              }}
                            />{" "}
                            {o}
                          </label>
                        ))
                      ) : objective ? (
                        <input
                          aria-label={"Trả lời câu " + (i + 1)}
                          value={s.answers[i] || ""}
                          onChange={(e) =>
                            update({
                              cursor: i,
                              answers: {
                                ...current.current!.answers,
                                [i]: e.target.value,
                              },
                            })
                          }
                          onBlur={() => void save().catch(() => {})}
                        />
                      ) : (
                        <>
                          <textarea
                            aria-label="Câu trả lời"
                            value={s.answers[i] || ""}
                            onChange={(e) =>
                              update({
                                answers: {
                                  ...current.current!.answers,
                                  [i]: e.target.value,
                                },
                              })
                            }
                            onBlur={() => void save().catch(() => {})}
                          />
                          {s.skill === "writing" && <p>{countWords(s.answers[i] || "")} từ</p>}
                          {s.skill === "speaking" && (
                            <VoiceRecordButton
                              key={s.skill + i}
                              value={s.answers[i] || ""}
                              maxChars={6000}
                              onChange={(text) => {
                                update({
                                  cursor: i,
                                  answers: { ...current.current!.answers, [i]: text },
                                });
                                void save().catch(() => {});
                              }}
                            />
                          )}
                        </>
                      )}
                    </fieldset>
                  </div>
                );
              })}
            </article>
          </div>
          <nav className="mock-index" aria-label="Danh sách câu hỏi">
            <div className="mock-parts">
              {groups.map((g, n) => (
                <button
                  key={g}
                  aria-pressed={g === q.group}
                  disabled={busy}
                  onClick={() =>
                    jump(s.questions.findIndex((x) => x.group === g))
                  }
                >
                  {s.skill === "writing" ? "Task" : "Phần"} {n + 1}
                </button>
              ))}
            </div>
            <div className="mock-numbers">
              {indices.map((i) => (
                <button
                  key={i}
                  disabled={busy}
                  aria-label={
                    "Đến câu " + (i + 1) + (s.answers[i]?.trim() ? " (đã trả lời)" : "")
                  }
                  aria-current={i === s.cursor ? "step" : undefined}
                  data-answered={Boolean(s.answers[i]?.trim())}
                  onClick={() => jump(i)}
                >
                  {i + 1}
                </button>
              ))}
            </div>
            {confirm ? (
              <dialog
                aria-label="Xác nhận nộp phần thi"
                className="mock-submit-dialog"
                ref={(node) => {
                  if (node && !node.open) node.showModal();
                }}
                onCancel={(event) => {
                  event.preventDefault();
                  if (!busy) ask(false);
                }}
              >
                <h3>Xác nhận nộp phần thi</h3>
                <p>
                  Còn{" "}
                  {s.questions.filter((_, i) => !s.answers[i]?.trim()).length}{" "}
                  câu chưa trả lời.
                </p>
                <p>
                  Nộp phần {s.skill[0].toUpperCase() + s.skill.slice(1)}? Sau khi nộp bạn sẽ không thể sửa câu trả
                  lời.
                </p>
                <button
                  className="mock-btn"
                  disabled={busy}
                  onClick={async () => {
                    lock(true);
                    try {
                      await save(true);
                      ask(false);
                    } catch {
                    } finally {
                      lock(false);
                    }
                  }}
                >
                  Xác nhận nộp
                </button>
                <button className="mock-btn mock-btn-quiet" disabled={busy} onClick={() => ask(false)}>
                  Làm tiếp
                </button>
              </dialog>
            ) : (
              <button className="mock-btn mock-submit" onClick={() => ask(true)}>
                <Send aria-hidden className="h-4 w-4" />
                Nộp phần thi
              </button>
            )}
          </nav>
          <details>
            <summary>Trợ lý quy chế</summary>
            {!!s.compaction_count && !!s.summary && (
              <aside aria-label="Tóm tắt hội thoại">
                <strong>Tóm tắt cuộc trò chuyện (đã rút gọn {s.compaction_count} lần)</strong>
                <ul>
                  <li>Mục tiêu: {String(s.summary.goal ?? "")}</li>
                  <li>Ràng buộc: {String(s.summary.constraints ?? "")}</li>
                  <li>
                    Đã xong:{" "}
                    {Array.isArray(s.summary.completed)
                      ? s.summary.completed.join(", ") || "chưa có"
                      : ""}
                  </li>
                  <li>Hiện tại: {String(s.summary.current ?? "")}</li>
                  <li>Lưu ý tiếp theo: {String(s.summary.risks_and_next ?? "")}</li>
                </ul>
              </aside>
            )}
            {s.messages.map(([a, b], i) => (
              <p key={i}>
                {a}
                <br />
                {b}
              </p>
            ))}
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  const r = await api(s.id + "/chat", "POST", {
                    text: message,
                  });
                  if (current.current)
                    show({
                      ...current.current,
                      messages: r.messages,
                      summary: r.summary,
                      compaction_count: r.compaction_count,
                    });
                  setMessage("");
                } catch (e) {
                  setError(String(e));
                }
              }}
            >
              <input
                required
                maxLength={1000}
                aria-label="Hỏi trợ lý"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
              />
              <button className="mock-btn">Gửi</button>
            </form>
          </details>
        </>
      )}
    </section>
  );
}
