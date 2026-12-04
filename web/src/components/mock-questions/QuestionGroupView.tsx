import "./mock-questions.css";
import { ChoiceGroup } from "./ChoiceGroup";
import { CompletionGroup } from "./CompletionGroup";
import { rangeLabel } from "./group-text";
import { MatchingGroup } from "./MatchingGroup";
import { MultiSelectGroup } from "./MultiSelectGroup";
import type { GroupContext } from "./types";

const CHOICE = new Set(["multiple_choice", "true_false_not_given", "yes_no_not_given"]);

/** One IELTS question group: "Questions 5–7", its exact instruction, then the layout for its type. */
export function QuestionGroupView({ ctx }: { ctx: GroupContext }) {
  const { group } = ctx;
  const body = CHOICE.has(group.type) ? (
    <ChoiceGroup ctx={ctx} />
  ) : group.type === "multiple_choice_multi" ? (
    <MultiSelectGroup ctx={ctx} />
  ) : group.type.startsWith("matching") && !group.template ? (
    <MatchingGroup ctx={ctx} />
  ) : (
    <CompletionGroup ctx={ctx} />
  );
  return (
    <section className="mq-group" data-group-type={group.type} aria-label={rangeLabel(group.first, group.last)}>
      <h4 className="mq-heading">{rangeLabel(group.first, group.last)}</h4>
      <p className="mock-group-rule mq-instruction">{group.instruction}</p>
      {body}
    </section>
  );
}
