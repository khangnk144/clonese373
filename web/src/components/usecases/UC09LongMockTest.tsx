import { useEffect, useRef, useState } from "react";
import { Highlighter, X } from "lucide-react";
import { ListeningTrack, audioKey } from "./ListeningTrack";
import "./mock-exam.css";

type Mark = { target: string; start: number; end: number; note: string };
type Question = {
  heading?: string;
  task_instruction?: string;
  topic: string;
  group: string;
  material: string;
  question_text: string;
  options?: string[];
  audio?: string;
  charts?: { title: string; columns: string[]; rows: (string | number)[][] }[];
};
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
  answers: Record<string, string>;
  marks: Mark[];
  pending: string[];
  /** Why a section is still pending: timeout | model_not_configured | model_error. */
  pending_reasons?: Record<string, string>;
  /** A null score is hidden until a teacher reviews it. */
  scores: Record<string, number | null>;
  score_status?: Record<string, { band_source: string; label: string }>;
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
const key = (n: number) => "mock-exam-bank-v2-" + n;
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

function Annotated({
  text,
  target,
  marks,
  change,
}: {
  text: string;
  target: string;
  marks: Mark[];
  change: (m: Mark[]) => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const [selection, select] = useState<[number, number] | null>(null);
  const [note, setNote] = useState("");
  const [editing, setEditing] = useState(false);
  const [top, setTop] = useState(0);
  function choose(start: number, end: number, y: number) {
    select([start, end]);
    setEditing(false);
    setNote(
      marks.find(
        (m) => m.target === target && m.start === start && m.end === end,
      )?.note || "",
    );
    setTop(y);
  }
  function commit(value: string) {
    if (!selection) return;
    const [start, end] = selection;
    change([
      ...marks.filter(
        (m) => m.target !== target || m.end <= start || m.start >= end,
      ),
      { target, start, end, note: value },
    ]);
    select(null);
    window.getSelection()?.removeAllRanges();
  }
  const local = marks
    .filter((m) => m.target === target)
    .sort((a, b) => a.start - b.start);
  const segments = [];
  let last = 0;
  for (const m of local) {
    segments.push(
      text.slice(last, m.start),
      <mark
        key={m.start}
        tabIndex={0}
        aria-label={m.note ? "Đoạn có ghi chú" : "Đoạn đã tô"}
        onClick={(e) =>
          choose(
            m.start,
            m.end,
            e.currentTarget.getBoundingClientRect().bottom -
              root.current!.getBoundingClientRect().top,
          )
        }
        onKeyDown={(e) => {
          if (e.key === "Enter")
            choose(
              m.start,
              m.end,
              e.currentTarget.getBoundingClientRect().bottom -
                root.current!.getBoundingClientRect().top,
            );
        }}
      >
        {text.slice(m.start, m.end)}
      </mark>,
    );
    last = m.end;
  }
  segments.push(text.slice(last));
  function capture() {
    const sel = window.getSelection();
    if (!root.current || !sel?.rangeCount || sel.isCollapsed) return;
    const range = sel.getRangeAt(0);
    if (!root.current.contains(range.commonAncestorContainer)) return;
    const prefix = range.cloneRange();
    prefix.selectNodeContents(root.current);
    prefix.setEnd(range.startContainer, range.startOffset);
    const start = prefix.toString().length;
    choose(
      start,
      start + range.toString().length,
      range.getBoundingClientRect().bottom -
        root.current.getBoundingClientRect().top,
    );
  }
  return (
    <div className="mock-annotated">
      <div
        className="mock-copy"
        ref={root}
        onMouseUp={capture}
        onTouchEnd={capture}
        onKeyUp={capture}
      >
        {segments}
      </div>
      {selection && (
        <div
          className="mock-annotation-tools"
          style={{ top: top + 4 }}
          onKeyDown={(e) => {
            if (e.key === "Escape") select(null);
          }}
        >
          {editing ? (
            <>
              <textarea
                autoFocus
                placeholder="Nhập ghi chú…"
                aria-label="Nội dung ghi chú"
                value={note}
                maxLength={2000}
                onChange={(e) => setNote(e.target.value)}
              />
              <button onClick={() => commit(note)}>Lưu ghi chú</button>
            </>
          ) : (
            <>
              <button
                aria-label="Tô đoạn đã chọn"
                title="Tô đoạn đã chọn"
                onClick={() => commit(note)}
              >
                <Highlighter size={18} />
              </button>
              <button onClick={() => setEditing(true)}>Ghi chú</button>
              {local.some(
                (m) => m.start === selection[0] && m.end === selection[1],
              ) && (
                <button
                  onClick={() => {
                    change(
                      marks.filter(
                        (m) =>
                          !(
                            m.target === target &&
                            m.start === selection[0] &&
                            m.end === selection[1]
                          ),
                      ),
                    );
                    select(null);
                  }}
                >
                  Xóa
                </button>
              )}
            </>
          )}
          <button aria-label="Đóng công cụ" onClick={() => select(null)}>
            <X size={16} />
          </button>
        </div>
      )}
    </div>
  );
}

export function UC09LongMockTest() {
  const [exam, render] = useState<Exam | null>(null),
    current = useRef<Exam | null>(null);
  const [error, setError] = useState(""),
    [busy, lock] = useState(false),
    [confirm, ask] = useState(false),
    [message, setMessage] = useState("");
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
  async function open(n: number) {
    lock(true);
    setError("");
    try {
      const id = localStorage.getItem(key(n));
      let s = id
        ? await api(id + "/reopen", "POST")
        : await api("papers/" + n, "POST");
      localStorage.setItem(key(n), s.id);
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
  const warn = error && <p role="alert">{error}</p>;
  if (!exam)
    return (
      <section className="mock">
        <h1>Thi thử IELTS Academic</h1>
        <div className="mock-catalog">
          {[1, 2, 3].map((n) => (
            <article key={n}>
              <h2>Bài thi thử {n}</h2>
              <p>Reading · Listening · Writing · Speaking</p>
              <p>175 phút</p>
              <button disabled={busy} onClick={() => open(n)}>
                {localStorage.getItem(key(n)) ? "Mở lại phiên" : "Bắt đầu thi"}
              </button>
            </article>
          ))}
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
            <p key={k}>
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
              localStorage.removeItem(key(s.number));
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
              {q.charts?.map((c) => (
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
              ))}
            </article>
            <article>
              {objective && (
                <h3>
                  Phần {groups.indexOf(q.group) + 1} · Câu {indices[0] + 1}–
                  {indices[indices.length - 1] + 1}
                </h3>
              )}
              {booking && !q.task_instruction && (
                <div className="mock-instructions">
                  <p>Complete the booking form below.</p>
                  <p>
                    Write <strong>ONE WORD AND/OR A NUMBER</strong> for each
                    answer.
                  </p>
                  <h3>Lantern Kitchen Cooking School · Booking form</h3>
                </div>
              )}
              {(objective ? indices : [s.cursor]).map((i) => {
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
