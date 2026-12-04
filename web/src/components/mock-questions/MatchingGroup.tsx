import { OptionBox, OptionSelect } from "./AnswerFields";
import { groupIndexes } from "./group-text";
import type { GroupContext } from "./types";

/** Headings, information, features, sentence endings and listening matching: a shared option
 * box above one drop-down per question. */
export function MatchingGroup({ ctx }: { ctx: GroupContext }) {
  const options = ctx.group.options ?? [];
  return (
    <>
      <OptionBox title={ctx.group.options_title} options={options} />
      {groupIndexes(ctx).map((i) => (
        <div className="mq-row" key={i}>
          <span className="mq-row-text">
            {ctx.renderText(ctx.questions[i].question_text, "q" + i)}
          </span>
          <OptionSelect ctx={ctx} index={i} options={options} />
        </div>
      ))}
    </>
  );
}
