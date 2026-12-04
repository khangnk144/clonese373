import { groupIndexes } from "./group-text";
import type { GroupContext } from "./types";

/** Multiple choice, TRUE/FALSE/NOT GIVEN and YES/NO/NOT GIVEN: one radio list per question. */
export function ChoiceGroup({ ctx }: { ctx: GroupContext }) {
  return (
    <>
      {groupIndexes(ctx).map((i) => {
        const q = ctx.questions[i];
        return (
          <div
            className="mock-item"
            id={"mock-item-" + i}
            key={i}
            onFocus={() => ctx.focusQuestion(i)}
          >
            <strong>Câu {i + 1}</strong>
            {ctx.renderText(q.question_text, "q" + i)}
            <fieldset disabled={ctx.disabled}>
              {(q.options ?? []).map((o) => (
                <label key={o}>
                  <input
                    type="radio"
                    name={"question-" + i}
                    checked={ctx.answers[i] === o}
                    onChange={() => {
                      ctx.setAnswers({ [i]: o });
                      ctx.commit();
                    }}
                  />{" "}
                  {o}
                </label>
              ))}
            </fieldset>
          </div>
        );
      })}
    </>
  );
}
