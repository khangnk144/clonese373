import { useEffect, useRef, useState } from "react";
import "./mock-exam.css";

type Mark = { target: string; start: number; end: number; note: string };
type Question = {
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
  questions: Question[];
  answers: Record<string, string>;
  marks: Mark[];
  pending: string[];
  scores: Record<string, number>;
  overall: number | null;
  messages: string[][];
};
const key = (n: number) => "mock-exam-" + n;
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
  if (!response.ok)
    throw new Error((await response.json()).detail || "Không thể lưu phiên.");
  return response.json();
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
  const local = marks
    .filter((m) => m.target === target)
    .sort((a, b) => a.start - b.start);
  const segments = [];
  let last = 0;
  for (const m of local) {
    segments.push(
      text.slice(last, m.start),
      <mark key={m.start} title={m.note}>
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
    select([start, start + range.toString().length]);
    setNote("");
  }
  return (
    <>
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
        <div className="mock-tools">
          <input
            aria-label="Ghi chú đoạn chọn"
            placeholder="Ghi chú (tuỳ chọn)"
            maxLength={2000}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <button
            onClick={() => {
              const [start, end] = selection;
              change([
                ...marks.filter(
                  (m) =>
                    m.target !== target || m.end <= start || m.start >= end,
                ),
                { target, start, end, note },
              ]);
              select(null);
            }}
          >
            Tô đậm / lưu ghi chú
          </button>
          <button onClick={() => select(null)}>Huỷ</button>
        </div>
      )}
      {local.map((m) => (
        <div className="mock-note" key={m.start}>
          {text.slice(m.start, m.end)} {m.note && " · " + m.note}{" "}
          <button
            aria-label="Xóa đánh dấu"
            onClick={() => change(marks.filter((x) => x !== m))}
          >
            ×
          </button>
        </div>
      ))}
    </>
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
  function save(submit = false) {
    const epoch = generation.current;
    const work = queue.current.then(async () => {
      const s = current.current;
      if (!s || epoch !== generation.current || s.skill === "done") return;
      const result = await api(s.id, "PUT", {
        revision: s.revision,
        cursor: s.cursor,
        answers: s.answers,
        marks: s.marks,
        confirm_submit: submit,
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
              pending: result.pending,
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
    }, 2000);
    return () => clearInterval(tick);
  }, [exam?.id]);
  async function open(n: number) {
    lock(true);
    setError("");
    try {
      const id = localStorage.getItem(key(n));
      let s = id ? await api(id) : await api("papers/" + n, "POST");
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
              <p>Listening · Reading · Writing · Speaking</p>
              <p>164 phút</p>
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
  const time = Math.ceil(s.remaining);
  return (
    <section className="mock">
      <header>
        <button onClick={leave} disabled={busy}>
          ← Danh sách đề
        </button>
        <h1>Bài thi thử {s.number}</h1>
      </header>
      {warn}
      {s.skill === "done" ? (
        <article>
          <h2>Kết quả bốn kỹ năng</h2>
          <p>
            Band ước lượng để luyện tập. Speaking dạng văn bản không đánh giá
            phát âm.
          </p>
          {["listening", "reading", "writing", "speaking"].map((k) => (
            <p key={k}>
              {k}: {s.scores[k] ?? "Chờ chấm"}
            </p>
          ))}
          <strong>Overall: {s.overall ?? "Chờ đủ bốn điểm"}</strong>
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
      ) : (
        <>
          <header>
            <h2>{s.skill.toUpperCase()}</h2>
            <strong>
              Thời gian còn lại {Math.floor(time / 60)}:
              {String(time % 60).padStart(2, "0")}
            </strong>
          </header>
          {time <= 300 && <p role="status">{time ? "Còn dưới 5 phút. Hãy kiểm tra câu trả lời trước khi nộp." : "Đã hết giờ. Vui lòng xác nhận nộp phần thi."}</p>}
          <div className="mock-layout">
            <article>
              <h3>{q.topic}</h3>
              {q.audio && <audio key={q.audio} controls src={q.audio} />}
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
              <h3>
                Câu {s.cursor + 1} / {s.questions.length}
              </h3>
              <Annotated
                key={s.skill + s.cursor}
                text={q.question_text}
                target={"q" + s.cursor}
                marks={s.marks}
                change={(marks) => update({ marks })}
              />
              <fieldset disabled={!time || busy}>
                {q.options?.length ? (
                  q.options.map((o) => (
                    <label key={o}>
                      <input
                        type="radio"
                        name="choice"
                        checked={s.answers[s.cursor] === o}
                        onChange={() => {
                          update({ answers: { ...s.answers, [s.cursor]: o } });
                          void save().catch(() => {});
                        }}
                      />{" "}
                      {o}
                    </label>
                  ))
                ) : (
                  <textarea
                    aria-label="Câu trả lời"
                    value={s.answers[s.cursor] || ""}
                    onChange={(e) =>
                      update({
                        answers: { ...s.answers, [s.cursor]: e.target.value },
                      })
                    }
                    onBlur={() => void save().catch(() => {})}
                  />
                )}
              </fieldset>
              <div className="mock-tools">
                {[-1, 1].map((step) => (
                  <button
                    key={step}
                    disabled={
                      busy ||
                      s.cursor + step < 0 ||
                      s.cursor + step >= s.questions.length
                    }
                    onClick={() => {
                      update({ cursor: s.cursor + step });
                      void save().catch(() => {});
                    }}
                  >
                    {step < 0 ? "Câu trước" : "Câu sau"}
                  </button>
                ))}
              </div>
              {confirm ? (
                <div role="alert">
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
                </div>
              ) : (
                <button onClick={() => ask(true)}>Nộp phần thi</button>
              )}
            </article>
          </div>
          <details>
            <summary>Trợ lý quy chế</summary>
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
                    show({ ...current.current, messages: r.messages });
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
