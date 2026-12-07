import { groupIndexes } from "./group-text";
import type { GroupContext } from "./types";

/** "Choose TWO letters": checkboxes limited to `choose`. The ticked letters fill the group's
 * question slots in option order; the server scores each correct letter once, in any order. */
export function MultiSelectGroup({ ctx }: { ctx: GroupContext }) {
  const { group } = ctx;
  const slots = groupIndexes(ctx);
  const options = group.options ?? [];
  const limit = group.choose ?? slots.length;
  const chosen = new Set(slots.map((i) => ctx.answers[i]).filter(Boolean));
  function toggle(label: string) {
    const next = new Set(chosen);
    if (next.has(label)) next.delete(label);
    else if (next.size < limit) next.add(label);
    else return;
    const ordered = options.map((o) => o.label).filter((l) => next.has(l));
    ctx.setAnswers(Object.fromEntries(slots.map((i, k) => [i, ordered[k] ?? ""])));
    ctx.commit();
  }
  return (
    <div className="mock-item" id={"mock-item-" + group.first} onFocus={() => ctx.focusQuestion(group.first)}>
      <strong>
        Câu {group.first + 1}–{group.last + 1}
      </strong>
      {ctx.renderText(group.stem ?? ctx.questions[group.first].question_text, "q" + group.first)}
      <fieldset disabled={ctx.disabled}>
        {options.map((o) => (
          <label key={o.label}>
            <input
              type="checkbox"
              checked={chosen.has(o.label)}
              disabled={!chosen.has(o.label) && chosen.size >= limit}
              onChange={() => toggle(o.label)}
            />{" "}
            <b>{o.label}</b> {o.text}
          </label>
        ))}
      </fieldset>
      <p className="mq-hint" role="status">
        Đã chọn {chosen.size}/{limit}
      </p>
    </div>
  );
}
