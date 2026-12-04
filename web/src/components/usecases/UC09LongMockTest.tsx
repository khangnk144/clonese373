import { useEffect, useRef, useState } from "react";
import { AnnotatedText as Annotated, type Mark } from "../mock/AnnotatedText";
import { QuestionGroupView } from "../mock-questions/QuestionGroupView";
import type { QuestionGroup } from "../mock-questions/types";
import { WritingDiagramFigure } from "../writing/WritingDiagramFigure";
import type { WritingFigureData } from "../../types/writing";
import { ListeningTrack, audioKey } from "./ListeningTrack";
import { MockWritingTaskResults, type MockWritingTask } from "./MockWritingTaskResults";
import "./mock-exam.css";
import { useAuth } from "../auth/AuthGate";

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
      `API thi thử trả về HTTP ${response.status} khi gọi ${method} /api/mock/${path}. Kiểm tra backend tại http://127.0.0.1:8000/docs và thử lại.`,
    );
  }
  return payload;
}

export function UC09LongMockTest() {
  const userId = useAuth().user.user_id;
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
      <section className="mock">
        <h1>Thi thử IELTS Academic</h1>
        <div className="mock-catalog">
          {[1, 2, 3].map((n) => {
            // A paper still being written cannot be started, but a saved exam on it can resume.
            const resumable = Boolean(savedId(n));
            const status = papers.find((p) => p.number === n);
            const writing = status && !status.ready && !resumable;
            return (
              <article key={n}>
                <h2>Bài thi thử {n}</h2>
                <p>Reading · Listening · Writing · Speaking</p>
                <p>175 phút</p>
                {writing && <p role="note" title={status.why}>Đang soạn nội dung, chưa mở thi.</p>}
                <button disabled={busy || Boolean(writing)} onClick={() => open(n)}>
                  {resumable ? "Tiếp tục" : "Bắt đầu thi"}
                </button>
                {resumable && (
                  <button
                    className="mock-restart"
                    disabled={busy}
                    onClick={() => void restart(n, Boolean(status?.ready))}
                  >
                    Làm lại từ đầu
                  </button>
                )}
              </article>
            );
          })}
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
  return (
    <section className="mock">
      <header>
        <button onClick={leave} disabled={busy}>
          ← Danh sách đề
        </button>
        <h1>Bài thi thử {s.number}</h1>
        {s.draft_items && (
          <span
            className="mock-draft-badge"
            role="note"
            title="Một số câu hỏi chưa được người duyệt xác nhận; điểm chỉ để tham khảo."
          >
            {DRAFT_BADGE}
          </span>
        )}
      </header>
      {warn}
      {s.skill === "done" ? (
        <article>
          <h2>Kết quả bốn kỹ năng</h2>
          <p className="mock-disclaimer">{s.disclaimer ?? DISCLAIMER_TEXT}</p>
          <p>Speaking dạng văn bản không đánh giá phát âm.</p>
          {["reading", "listening", "writing", "speaking"].map((k) => (
            <div key={k}>
              <p>
                {k}:{" "}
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
          <strong>
            Overall:{" "}
            {s.overall ??
              (["writing", "speaking"].some(
                (k) => s.score_status?.[k]?.band_source === "pending_review",
              )
                ? PENDING_REVIEW
                : "Chờ đủ bốn điểm")}
          </strong>
          <p className="mock-disclaimer">{s.disclaimer ?? DISCLAIMER_TEXT}</p>
          {!!s.pending.length && (
            <button
              onClick={() =>
                api(s.id + "/retry", "POST").catch((e) => setError(e.message))
              }
            >
              Thử chấm lại
            </button>
          )}
          <button
            onClick={() => {
              localStorage.removeItem(key(userId, s.number));
              show(null);
            }}
          >
            Kết thúc và về danh sách
          </button>
        </article>
      ) : s.paused ? (
        <article>
          <h2>Đã tạm dừng · {s.skill.toUpperCase()}</h2>
          <p>
            Đã lưu bài và thời gian còn lại: {Math.floor(time / 60)}:
            {String(time % 60).padStart(2, "0")}.
          </p>
          <button disabled={busy} onClick={togglePause}>
            Tiếp tục làm bài
          </button>
        </article>
      ) : (
        <>
          <header>
            <h2>{s.skill.toUpperCase()}</h2>
            <button disabled={busy} onClick={togglePause}>
              Tạm dừng
            </button>
            <strong>
              Thời gian còn lại {Math.floor(time / 60)}:
              {String(time % 60).padStart(2, "0")}
            </strong>
          </header>
          {time <= 300 && (
            <p role="status">
              {time
                ? "Còn dưới 5 phút. Hãy kiểm tra câu trả lời trước khi nộp."
                : "Đã hết giờ. Vui lòng xác nhận nộp phần thi."}
            </p>
          )}
          <div className={"mock-layout mock-" + s.skill}>
            <article>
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
            <article>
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
                  aria-label={"Đến câu " + (i + 1)}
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
                  Nộp phần {s.skill}? Sau khi nộp bạn sẽ không thể sửa câu trả
                  lời.
                </p>
                <button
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
                <button disabled={busy} onClick={() => ask(false)}>
                  Làm tiếp
                </button>
              </dialog>
            ) : (
              <button onClick={() => ask(true)}>Nộp phần thi</button>
            )}
          </nav>
          <details>
            <summary>Trợ lý quy chế</summary>
            {!!s.compaction_count && !!s.summary && (
              <aside aria-label="Tóm tắt hội thoại">
                <strong>Tóm tắt phiên (lần {s.compaction_count})</strong>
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
              <button>Gửi</button>
            </form>
          </details>
        </>
      )}
    </section>
  );
}
