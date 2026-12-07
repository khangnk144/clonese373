/** UC-09 results: Writing band per task, why a task scored 0, and the section formula. */

export type MockWritingTask = {
  task: number;
  /** null while the section band waits for a teacher (hidden together with it). */
  band: number | null;
  words: number;
  min_words: number;
  empty: boolean;
  invalid?: boolean;
  flags: string[];
  criteria: { criterion: string; band: number | null; comment: string; quotes: string[] }[];
};

const CRITERIA: Record<string, string> = {
  task_achievement: "Task Achievement",
  task_response: "Task Response",
  coherence_cohesion: "Coherence & Cohesion",
  lexical_resource: "Lexical Resource",
  grammatical_range_accuracy: "Grammar",
};
const FLAGS: Record<string, string> = {
  off_topic: "có dấu hiệu lạc đề",
  possible_plagiarism: "nghi trùng lặp với bài có sẵn",
  injection_detected: "bài có câu ra lệnh cho máy chấm (đã bị bỏ qua)",
};

const band = (value: number | null) => (value === null ? "—" : value.toFixed(1));

function note(t: MockWritingTask, hidden: boolean) {
  const weight = t.task === 2 ? " (Task 2 tính hệ số 2)" : "";
  if (t.empty) return `Task ${t.task} bỏ trống${hidden ? "" : ` → 0 điểm${weight}`}.`;
  if (t.invalid)
    return `Bài không chấm được (quá dài hoặc chứa chuỗi điều khiển của hệ thống)${hidden ? "" : ` → 0 điểm${weight}`}.`;
  const parts = [
    t.words < t.min_words
      ? `${t.words} từ, dưới mức tối thiểu ${t.min_words} từ`
      : `${t.words} từ`,
    ...t.flags.filter((f) => FLAGS[f]).map((f) => FLAGS[f]),
  ];
  return parts.join("; ") + ".";
}

export function MockWritingTaskResults({
  tasks,
  section,
  adjusted,
}: {
  tasks: MockWritingTask[];
  /** The Writing section band shown to the learner (null = hidden). */
  section: number | null;
  /** The teacher changed the section band; task bands stay the AI estimates. */
  adjusted: boolean;
}) {
  const hidden = section === null;
  const [t1, t2] = tasks;
  return (
    <div className="mock-writing-tasks">
      <ul>
        {tasks.map((t) => (
          <li key={t.task}>
            <b>
              Task {t.task}: {hidden ? "ẩn đến khi giáo viên duyệt" : band(t.band)}
            </b>{" "}
            <span>{note(t, hidden)}</span>
            {t.criteria.length > 0 && (
              <details>
                <summary>Nhận xét và dẫn chứng theo tiêu chí</summary>
                <ul>
                  {t.criteria.map((c) => (
                    <li key={c.criterion}>
                      <b>
                        {CRITERIA[c.criterion] ?? c.criterion}
                        {c.band === null ? "" : `: ${band(c.band)}`}
                      </b>{" "}
                      {c.comment}
                      {c.quotes.map((q) => (
                        <q key={q}>{q}</q>
                      ))}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </li>
        ))}
      </ul>
      <p className="mock-writing-formula">
        Writing = (Task 1 + 2 × Task 2) / 3, làm tròn 0.5
        {!hidden && !adjusted && t1 && t2
          ? `: (${band(t1.band)} + 2 × ${band(t2.band)}) / 3 → ${band(section)}`
          : ""}
        .
      </p>
      {adjusted && (
        <p className="mock-writing-formula">
          Giáo viên đã sửa điểm phần Writing; điểm từng task là ước lượng ban đầu của AI.
        </p>
      )}
    </div>
  );
}
