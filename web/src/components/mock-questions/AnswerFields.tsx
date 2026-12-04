import type { GroupContext, GroupOption } from "./types";

/** A typed answer box for question `index` (completion types). */
export function BlankInput({ ctx, index }: { ctx: GroupContext; index: number }) {
  return (
    <span className="mq-blank" id={"mock-item-" + index}>
      <b>{index + 1}</b>
      <input
        aria-label={"Trả lời câu " + (index + 1)}
        disabled={ctx.disabled}
        autoComplete="off"
        value={ctx.answers[index] || ""}
        onFocus={() => ctx.focusQuestion(index)}
        onChange={(e) => ctx.setAnswers({ [index]: e.target.value })}
        onBlur={ctx.commit}
      />
    </span>
  );
}

/** A drop-down answer for question `index`: the value is the option label. */
export function OptionSelect({
  ctx,
  index,
  options,
}: {
  ctx: GroupContext;
  index: number;
  options: GroupOption[];
}) {
  return (
    <span className="mq-blank" id={"mock-item-" + index}>
      <b>{index + 1}</b>
      <select
        aria-label={"Chọn đáp án câu " + (index + 1)}
        disabled={ctx.disabled}
        value={ctx.answers[index] || ""}
        onFocus={() => ctx.focusQuestion(index)}
        onChange={(e) => {
          ctx.setAnswers({ [index]: e.target.value });
          ctx.commit();
        }}
      >
        <option value="">—</option>
        {options.map((o) => (
          <option key={o.label} value={o.label}>
            {o.label}
          </option>
        ))}
      </select>
    </span>
  );
}

/** The list of headings / people / words that matching answers refer to. */
export function OptionBox({
  title,
  options,
}: {
  title?: string;
  options: GroupOption[];
}) {
  return (
    <div className="mq-box" role="group" aria-label={title || "Danh sách lựa chọn"}>
      {title && <strong>{title}</strong>}
      <ul>
        {options.map((o) => (
          <li key={o.label}>
            <b>{o.label}</b> {o.text}
          </li>
        ))}
      </ul>
    </div>
  );
}
